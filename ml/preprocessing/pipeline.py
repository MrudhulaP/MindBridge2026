from __future__ import annotations

from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.impute import SimpleImputer
from sklearn.model_selection import train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_DATASET_PATH = REPO_ROOT / "ml" / "dataset" / "Student Depression Dataset.csv"

TARGET_COLUMN = "Depression"
ID_COLUMNS = ["id"]

NUMERIC_FEATURES = [
    "Age",
    "Academic Pressure",
    "Work Pressure",
    "CGPA",
    "Study Satisfaction",
    "Job Satisfaction",
    "Work/Study Hours",
    "Financial Stress",
]

CATEGORICAL_FEATURES = [
    "Gender",
    "City",
    "Profession",
    "Sleep Duration",
    "Dietary Habits",
    "Degree",
    "Have you ever had suicidal thoughts ?",
    "Family History of Mental Illness",
]

ALL_FEATURES = NUMERIC_FEATURES + CATEGORICAL_FEATURES


def load_raw_dataset(dataset_path: str | Path | None = None) -> pd.DataFrame:
    path = Path(dataset_path) if dataset_path else DEFAULT_DATASET_PATH
    if not path.exists():
        raise FileNotFoundError(f"Dataset not found at {path}")
    return pd.read_csv(path)


def inspect_dataset(df: pd.DataFrame) -> dict[str, Any]:
    missing_counts = {col: int(df[col].isna().sum()) for col in df.columns}
    # Also count empty strings or literal '?'/'NA' if object dtype
    for col in df.select_dtypes(include=["object", "string"]).columns:
        blank = int(df[col].fillna("").astype(str).str.strip().isin(["", "?", "NA", "nan"]).sum())
        missing_counts[col] = max(missing_counts[col], blank)

    feature_subset = [c for c in df.columns if c not in ID_COLUMNS]
    target_counts = {str(k): int(v) for k, v in df[TARGET_COLUMN].value_counts().items()}
    total = len(df)
    return {
        "rows": int(df.shape[0]),
        "columns": int(df.shape[1]),
        "column_names": list(df.columns),
        "dtypes": {col: str(dtype) for col, dtype in df.dtypes.items()},
        "missing_values": missing_counts,
        "exact_duplicate_rows": int(df.duplicated().sum()),
        "duplicate_feature_rows_excluding_id": int(df.duplicated(subset=feature_subset).sum()),
        "target_variable": TARGET_COLUMN,
        "class_distribution": target_counts,
        "positive_class_ratio": round(target_counts.get("1", 0) / max(total, 1), 4),
    }


def clean_dataset(df: pd.DataFrame) -> tuple[pd.DataFrame, dict[str, int]]:
    cleaned = df.copy()
    # Drop identifier column before duplicate checking on features+target
    cleaned = cleaned.drop(columns=[c for c in ID_COLUMNS if c in cleaned.columns])

    # Coerce numeric columns safely
    for col in NUMERIC_FEATURES:
        cleaned[col] = pd.to_numeric(cleaned[col], errors="coerce")

    # Normalize categorical strings
    for col in CATEGORICAL_FEATURES:
        cleaned[col] = (
            cleaned[col]
            .fillna("Unknown")
            .astype(str)
            .str.strip()
            .replace({"": "Unknown", "?": "Unknown"})
        )

    before_dedup = len(cleaned)
    cleaned = cleaned.drop_duplicates().reset_index(drop=True)
    duplicates_removed = before_dedup - len(cleaned)

    cleaned[TARGET_COLUMN] = pd.to_numeric(cleaned[TARGET_COLUMN], errors="raise").astype(int)
    return cleaned, {"duplicates_removed": int(duplicates_removed), "rows_after_cleaning": int(len(cleaned))}


def build_preprocessor() -> ColumnTransformer:
    numeric_transformer = Pipeline(
        steps=[
            ("imputer", SimpleImputer(strategy="median")),
            ("scaler", StandardScaler()),
        ]
    )
    categorical_transformer = Pipeline(
        steps=[
            ("imputer", SimpleImputer(strategy="most_frequent")),
            ("encoder", OneHotEncoder(handle_unknown="ignore", sparse_output=False)),
        ]
    )
    return ColumnTransformer(
        transformers=[
            ("num", numeric_transformer, NUMERIC_FEATURES),
            ("cat", categorical_transformer, CATEGORICAL_FEATURES),
        ],
        remainder="drop",
    )


def split_dataset(
    cleaned_df: pd.DataFrame,
    test_size: float = 0.2,
    random_state: int = 42,
):
    X = cleaned_df[ALL_FEATURES]
    y = cleaned_df[TARGET_COLUMN]
    return train_test_split(
        X,
        y,
        test_size=test_size,
        random_state=random_state,
        stratify=y,
    )
