"""
MindBridge ML Engine
1. Non-diagnostic weighted support-level scoring for custom student check-ins.
2. Bridge to the trained Student Depression Dataset model (ml/inference/predictor.py)
   for structured survey-profile research demonstrations.
"""
from __future__ import annotations

import sys
from pathlib import Path
import numpy as np

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from ml.inference.predictor import (  # noqa: E402
    get_model_evaluation_summary,
    predict_dataset_profile,
)


def compute_support_level(assessment: dict) -> dict:
    """
    Computes non-diagnostic support need from MindBridge's check-in scales (1–5).
    Accepts both legacy keys (overwhelm, connection) and expanded check-in keys
    (academic_pressure, stress_level, sleep_quality, energy_level, study_life_balance,
    social_connection / social_support, overall_wellbeing / overall).
    """
    positive_scores: list[float] = []

    mood_val = assessment.get("mood", assessment.get("mood_score"))
    if mood_val is not None:
        positive_scores.append(float(mood_val))

    # Higher academic_pressure / overwhelm / stress_level means heavier strain -> invert on 1..5
    pressure_val = assessment.get("academic_pressure", assessment.get("overwhelm"))
    if pressure_val is not None:
        positive_scores.append(6.0 - float(pressure_val))

    if assessment.get("stress_level") is not None:
        positive_scores.append(6.0 - float(assessment["stress_level"]))

    for pos_key, alt_key in [
        ("concentration", None),
        ("social_connection", "social_support"),
        ("sleep_quality", "sleep"),
        ("energy_level", None),
        ("study_life_balance", None),
        ("overall_wellbeing", "overall"),
    ]:
        val = assessment.get(pos_key)
        if val is None and alt_key:
            val = assessment.get(alt_key)
        if val is None and pos_key == "social_connection":
            val = assessment.get("connection")
        if val is not None:
            positive_scores.append(float(val))

    if not positive_scores:
        positive_scores = [3.0]

    mean_score = float(np.mean(positive_scores))
    mean_score = max(1.0, min(5.0, mean_score))

    if mean_score >= 3.8:
        level = "Low"
        description = (
            "Your responses suggest a generally steady well-being range. "
            "Continuing supportive habits and campus connections is encouraged."
        )
    elif mean_score >= 2.5:
        level = "Moderate"
        description = (
            "Your responses suggest some areas—such as study load, sleep, or stress—that may "
            "benefit from extra self-help tools, peer connection, or mentoring."
        )
    else:
        level = "High"
        description = (
            "Your responses suggest you may be carrying heavy pressure right now. "
            "Connecting with a counsellor, mentor, or trusted support network is recommended."
        )

    return {
        "support_level": level,
        "description": description,
        "recommendations": _get_recommendations(level),
        "well_being_score": round(mean_score, 2),
        "prediction_source": "checkin_heuristic",
    }


def _get_recommendations(level: str) -> list[str]:
    base = ["Self-help resources", "Well-being check-ins"]
    if level == "Low":
        return base + ["Campus activities", "Mindfulness & focus sessions"]
    if level == "Moderate":
        return base + ["Academic mentoring", "Peer-support circles"]
    return base + ["Academic mentoring", "Peer-support circles", "Counsellor consultation"]


__all__ = [
    "compute_support_level",
    "predict_dataset_profile",
    "get_model_evaluation_summary",
]
