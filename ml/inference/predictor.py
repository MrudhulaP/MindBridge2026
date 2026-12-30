from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import joblib
import pandas as pd

ML_ROOT = Path(__file__).resolve().parents[1]
MODEL_PATH = ML_ROOT / "saved_models" / "student_support_model.joblib"
METRICS_PATH = ML_ROOT / "evaluation" / "metrics.json"

_cached_artifact: dict[str, Any] | None = None


def load_model_artifact() -> dict[str, Any] | None:
    global _cached_artifact
    if _cached_artifact is None and MODEL_PATH.exists():
        _cached_artifact = joblib.load(MODEL_PATH)
    return _cached_artifact


def get_model_evaluation_summary() -> dict[str, Any] | None:
    if not METRICS_PATH.exists():
        return None
    with open(METRICS_PATH, "r", encoding="utf-8") as f:
        data = json.load(f)
    if "dataset_path" in data:
        data["dataset_path"] = "ml/dataset/Student Depression Dataset.csv"
    return data


def predict_dataset_profile(payload: dict[str, Any]) -> dict[str, Any]:
    """
    Runs inference on structured student-survey attributes matching the
    Student Depression Dataset schema. Framing is strictly non-diagnostic
    support-level estimation.
    """
    artifact = load_model_artifact()
    if artifact is None:
        raise FileNotFoundError("Trained model artifact not found. Run ml/training/train_models.py first.")

    pipeline = artifact["pipeline"]
    feature_columns = artifact["feature_columns"]

    row = {
        "Age": float(payload.get("age", 20)),
        "Academic Pressure": float(payload.get("academic_pressure", 3)),
        "Work Pressure": float(payload.get("work_pressure", 0)),
        "CGPA": float(payload.get("cgpa", 7.5)),
        "Study Satisfaction": float(payload.get("study_satisfaction", 3)),
        "Job Satisfaction": float(payload.get("job_satisfaction", 0)),
        "Work/Study Hours": float(payload.get("work_study_hours", 6)),
        "Financial Stress": float(payload.get("financial_stress", 2)),
        "Gender": str(payload.get("gender", "Male")),
        "City": str(payload.get("city", "Unknown")),
        "Profession": str(payload.get("profession", "Student")),
        "Sleep Duration": str(payload.get("sleep_duration", "5-6 hours")),
        "Dietary Habits": str(payload.get("dietary_habits", "Moderate")),
        "Degree": str(payload.get("degree", "B.Tech")),
        "Have you ever had suicidal thoughts ?": str(payload.get("suicidal_thoughts", "No")),
        "Family History of Mental Illness": str(payload.get("family_history", "No")),
    }
    df = pd.DataFrame([row], columns=feature_columns)

    prob = float(pipeline.predict_proba(df)[0][1])
    if prob >= 0.67:
        support_tier = "High"
    elif prob >= 0.35:
        support_tier = "Moderate"
    else:
        support_tier = "Low"

    factors = []
    if row["Academic Pressure"] >= 4:
        factors.append("Elevated academic pressure rating")
    if row["Sleep Duration"] in {"Less than 5 hours", "5-6 hours"}:
        factors.append(f"Shorter sleep duration ({row['Sleep Duration']})")
    if row["Financial Stress"] >= 4:
        factors.append("Elevated financial stress rating")
    if row["Study Satisfaction"] <= 2:
        factors.append("Lower study satisfaction")
    if row["Work/Study Hours"] >= 8:
        factors.append("Long daily work/study hours")
    if not factors:
        factors.append("Balanced academic and lifestyle profile indicators")

    return {
        "model_name": artifact["primary_model_name"],
        "prediction_source": "dataset_ml",
        "support_need_tier": support_tier,
        "predicted_class": int(prob >= 0.5),
        "risk_probability": round(prob, 4),
        "contributing_factors": factors,
        "disclaimer": (
            "Dataset-derived research estimate based on the Student Depression Dataset. "
            "This is NOT a clinical diagnosis and requires local validation before institutional decision-making."
        ),
    }
