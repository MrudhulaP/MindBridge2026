from __future__ import annotations

import json
import sys
from datetime import datetime, timezone
from pathlib import Path

import joblib
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import seaborn as sns
from sklearn.ensemble import RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    accuracy_score,
    classification_report,
    confusion_matrix,
    f1_score,
    precision_score,
    recall_score,
    roc_auc_score,
)
from sklearn.pipeline import Pipeline

ML_ROOT = Path(__file__).resolve().parents[1]
REPO_ROOT = ML_ROOT.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from ml.preprocessing.pipeline import (
    ALL_FEATURES,
    DEFAULT_DATASET_PATH,
    build_preprocessor,
    clean_dataset,
    inspect_dataset,
    load_raw_dataset,
    split_dataset,
)

SAVED_MODELS_DIR = ML_ROOT / "saved_models"
EVALUATION_DIR = ML_ROOT / "evaluation"


def evaluate_model(name: str, model: Pipeline, X_test, y_test) -> dict:
    y_pred = model.predict(X_test)
    y_prob = model.predict_proba(X_test)[:, 1]
    cm = confusion_matrix(y_test, y_pred)
    report = classification_report(y_test, y_pred, output_dict=True, zero_division=0)
    return {
        "model_name": name,
        "accuracy": round(float(accuracy_score(y_test, y_pred)), 4),
        "precision": round(float(precision_score(y_test, y_pred, zero_division=0)), 4),
        "recall": round(float(recall_score(y_test, y_pred, zero_division=0)), 4),
        "f1_score": round(float(f1_score(y_test, y_pred, zero_division=0)), 4),
        "roc_auc": round(float(roc_auc_score(y_test, y_prob)), 4),
        "confusion_matrix": cm.tolist(),
        "classification_report": {
            label: (
                {k: round(float(v), 4) for k, v in vals.items()}
                if isinstance(vals, dict)
                else round(float(vals), 4)
            )
            for label, vals in report.items()
        },
    }


def save_plots(results: list[dict], rf_pipeline: Pipeline):
    EVALUATION_DIR.mkdir(parents=True, exist_ok=True)

    # 1. Confusion matrices side by side
    fig, axes = plt.subplots(1, len(results), figsize=(10, 4))
    if len(results) == 1:
        axes = [axes]
    for ax, res in zip(axes, results):
        cm = np.array(res["confusion_matrix"])
        sns.heatmap(cm, annot=True, fmt="d", cmap="Purples", ax=ax, cbar=False)
        ax.set_title(f"{res['model_name']}\nF1={res['f1_score']:.3f} | AUC={res['roc_auc']:.3f}")
        ax.set_xlabel("Predicted")
        ax.set_ylabel("Actual")
    plt.tight_layout()
    plt.savefig(EVALUATION_DIR / "confusion_matrices.png", dpi=150)
    plt.close(fig)

    # 2. Model metric comparison bar chart
    metric_keys = ["accuracy", "precision", "recall", "f1_score", "roc_auc"]
    x = np.arange(len(metric_keys))
    width = 0.35
    fig, ax = plt.subplots(figsize=(8, 4.5))
    for idx, res in enumerate(results):
        vals = [res[k] for k in metric_keys]
        ax.bar(x + (idx - 0.5) * width, vals, width, label=res["model_name"])
    ax.set_xticks(x)
    ax.set_xticklabels(["Accuracy", "Precision", "Recall", "F1-Score", "ROC-AUC"])
    ax.set_ylim(0, 1.05)
    ax.set_title("Student Depression Dataset — Model Comparison")
    ax.legend()
    plt.tight_layout()
    plt.savefig(EVALUATION_DIR / "model_comparison.png", dpi=150)
    plt.close(fig)

    # 3. Top Random Forest feature importances
    pre = rf_pipeline.named_steps["preprocessor"]
    clf = rf_pipeline.named_steps["classifier"]
    feature_names = pre.get_feature_names_out()
    importances = clf.feature_importances_
    top_idx = np.argsort(importances)[-12:]
    fig, ax = plt.subplots(figsize=(8, 5))
    ax.barh([feature_names[i].replace("num__", "").replace("cat__", "") for i in top_idx], importances[top_idx], color="#6366f1")
    ax.set_title("Random Forest — Top 12 Feature Importances")
    ax.set_xlabel("Importance")
    plt.tight_layout()
    plt.savefig(EVALUATION_DIR / "feature_importances.png", dpi=150)
    plt.close(fig)


def train_and_evaluate(dataset_path: str | Path | None = None) -> dict:
    raw_df = load_raw_dataset(dataset_path or DEFAULT_DATASET_PATH)
    eda = inspect_dataset(raw_df)
    cleaned_df, clean_stats = clean_dataset(raw_df)
    X_train, X_test, y_train, y_test = split_dataset(cleaned_df)

    lr_pipeline = Pipeline(
        steps=[
            ("preprocessor", build_preprocessor()),
            ("classifier", LogisticRegression(max_iter=1000, class_weight="balanced", random_state=42)),
        ]
    )
    rf_pipeline = Pipeline(
        steps=[
            ("preprocessor", build_preprocessor()),
            (
                "classifier",
                RandomForestClassifier(
                    n_estimators=180,
                    max_depth=16,
                    min_samples_leaf=3,
                    class_weight="balanced",
                    n_jobs=-1,
                    random_state=42,
                ),
            ),
        ]
    )

    lr_pipeline.fit(X_train, y_train)
    rf_pipeline.fit(X_train, y_train)

    lr_metrics = evaluate_model("Logistic Regression (Baseline)", lr_pipeline, X_test, y_test)
    rf_metrics = evaluate_model("Random Forest Classifier", rf_pipeline, X_test, y_test)

    # Select primary model strictly by test F1-score (with ROC-AUC tiebreak)
    if (rf_metrics["f1_score"], rf_metrics["roc_auc"]) >= (lr_metrics["f1_score"], lr_metrics["roc_auc"]):
        primary_name = rf_metrics["model_name"]
        primary_pipeline = rf_pipeline
        selection_reason = "Selected Random Forest Classifier based on higher or equal F1-score and ROC-AUC on stratified holdout split."
    else:
        primary_name = lr_metrics["model_name"]
        primary_pipeline = lr_pipeline
        selection_reason = "Selected Logistic Regression based on higher F1-score and ROC-AUC on stratified holdout split."

    SAVED_MODELS_DIR.mkdir(parents=True, exist_ok=True)
    EVALUATION_DIR.mkdir(parents=True, exist_ok=True)

    artifact_payload = {
        "pipeline": primary_pipeline,
        "primary_model_name": primary_name,
        "feature_columns": ALL_FEATURES,
        "trained_at": datetime.now(timezone.utc).isoformat(),
    }
    joblib.dump(artifact_payload, SAVED_MODELS_DIR / "student_support_model.joblib")
    joblib.dump(lr_pipeline, SAVED_MODELS_DIR / "logistic_regression_baseline.joblib")
    joblib.dump(rf_pipeline, SAVED_MODELS_DIR / "random_forest_model.joblib")

    save_plots([lr_metrics, rf_metrics], rf_pipeline)

    summary = {
        "dataset_path": str(dataset_path or DEFAULT_DATASET_PATH),
        "trained_at": artifact_payload["trained_at"],
        "dataset_inspection": eda,
        "cleaning_summary": clean_stats,
        "train_rows": int(len(X_train)),
        "test_rows": int(len(X_test)),
        "models": [lr_metrics, rf_metrics],
        "primary_model": primary_name,
        "selection_reason": selection_reason,
        "disclaimer": (
            "Dataset labels reflect historical survey responses and are NOT verified clinical diagnoses "
            "for local college students. Outputs must be used strictly for non-diagnostic support-navigation research."
        ),
    }

    with open(EVALUATION_DIR / "metrics.json", "w", encoding="utf-8") as f:
        json.dump(summary, f, indent=2)

    return summary


if __name__ == "__main__":
    result = train_and_evaluate()
    print("Training complete. Primary model:", result["primary_model"])
    for m in result["models"]:
        print(
            f" - {m['model_name']}: acc={m['accuracy']}, prec={m['precision']}, "
            f"rec={m['recall']}, f1={m['f1_score']}, auc={m['roc_auc']}"
        )
