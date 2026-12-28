import json
from datetime import date, datetime, timedelta, timezone
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from app.auth import require_role
from app.database import get_db
from app.ml_model import compute_support_level, get_model_evaluation_summary, predict_dataset_profile
from app.models.campus import Club, ClubAnnouncement, ClubMembership, Event, EventRegistration, StudentInterest
from app.models.counselling import Appointment, FollowUp, SupportPlan
from app.models.system import AnonymousSurvey, AnonymousSurveyResponse
from app.models.users import StudentProfile, User
from app.models.wellbeing import (
    Assessment,
    AssessmentResponse,
    ModelPrediction,
    MoodCheckin,
    MusicPreference,
    Recommendation,
    StudentGoal,
    StudentReflection,
    SupportJourneyEvent,
    SupportResource,
    VibesActivityLog,
)
from app.music import LANGUAGES, recommend
from app.nlp import CONCERN_CATEGORIES, classify_text
from app.services.audit import log_activity
from app.services.recommendations import (
    generate_support_recommendations,
    recommend_campus_activities,
    record_journey_step,
)

router = APIRouter(tags=["Student Portal & Core Support"])


# ---------------------------------------------------------------------------
# Schemas
# ---------------------------------------------------------------------------

class CheckInRequest(BaseModel):
    cadence: str = Field(default="daily")
    mood: Optional[float] = 3
    mood_label: Optional[str] = "Okay"
    overwhelm: Optional[float] = None
    academic_pressure: Optional[float] = None
    stress_level: Optional[float] = None
    concentration: Optional[float] = 3
    connection: Optional[float] = None
    social_support: Optional[float] = None
    social_connection: Optional[float] = None
    sleep: Optional[float] = None
    sleep_quality: Optional[float] = None
    energy_level: Optional[float] = 3
    study_life_balance: Optional[float] = 3
    overall: Optional[float] = None
    overall_wellbeing: Optional[float] = None
    note: Optional[str] = Field(default="", max_length=2000)
    checkin_date: Optional[str] = None


class CheckInUpdateRequest(BaseModel):
    mood_label: Optional[str] = Field(default=None, max_length=48)
    mood_score: Optional[float] = Field(default=None, ge=1, le=5)
    academic_pressure: Optional[float] = Field(default=None, ge=1, le=5)
    stress_level: Optional[float] = Field(default=None, ge=1, le=5)
    sleep_quality: Optional[float] = Field(default=None, ge=1, le=5)
    energy_level: Optional[float] = Field(default=None, ge=1, le=5)
    study_life_balance: Optional[float] = Field(default=None, ge=1, le=5)
    concentration: Optional[float] = Field(default=None, ge=1, le=5)
    social_connection: Optional[float] = Field(default=None, ge=1, le=5)
    overall_wellbeing: Optional[float] = Field(default=None, ge=1, le=5)
    note: Optional[str] = Field(default=None, max_length=2000)


class AnalyzeRequest(BaseModel):
    text: str
    assessment: Optional[dict] = {}


class ReflectionCreateRequest(BaseModel):
    title: str = Field(default="Personal reflection", max_length=160)
    content: str = Field(min_length=1, max_length=5000)
    mood_tag: str = Field(default="", max_length=48)
    selected_category: str = Field(default="", max_length=80)
    is_shared_with_counsellor: bool = False


class ReflectionUpdateRequest(BaseModel):
    title: Optional[str] = Field(default=None, max_length=160)
    content: Optional[str] = Field(default=None, min_length=1, max_length=5000)
    mood_tag: Optional[str] = Field(default=None, max_length=48)
    selected_category: Optional[str] = Field(default=None, max_length=80)
    is_shared_with_counsellor: Optional[bool] = None


class GoalCreateRequest(BaseModel):
    title: str = Field(min_length=2, max_length=160)
    category: str = Field(default="Well-being", max_length=64)
    target_count: int = Field(default=5, ge=1, le=60)


class GoalUpdateRequest(BaseModel):
    current_count: Optional[int] = Field(default=None, ge=0, le=100)
    status: Optional[str] = Field(default=None)


class JourneyActionRequest(BaseModel):
    step_key: str = Field(default="connect", max_length=48)
    title: str = Field(min_length=2, max_length=160)
    detail: str = Field(default="", max_length=500)
    reference_type: str = Field(default="", max_length=48)
    reference_id: str = Field(default="", max_length=64)


class VibesLogRequest(BaseModel):
    activity_type: str = Field(min_length=2, max_length=64)
    title: str = Field(min_length=2, max_length=160)
    duration_minutes: int = Field(default=5, ge=1, le=240)
    notes: str = Field(default="", max_length=500)


class MusicPreferencesRequest(BaseModel):
    languages: List[str] = Field(default_factory=lambda: ["Any"])
    genres: List[str] = Field(default_factory=lambda: ["Any"])


class MusicRecommendationsRequest(BaseModel):
    mood: Optional[str] = ""
    languages: List[str] = Field(default_factory=lambda: ["Any"])
    limit: int = Field(default=6, ge=1, le=12)
    surprise: bool = False


class MusicFavoritesRequest(BaseModel):
    favorites: List[str] = Field(default_factory=list)


class InterestsUpdateRequest(BaseModel):
    interests: List[str] = Field(default_factory=list)


class FollowUpCreateRequest(BaseModel):
    frequency: str = Field(default="weekly")  # daily | every_3_days | weekly | one_time | disabled
    due_date: Optional[str] = None
    prompt_message: str = Field(
        default="Hi! Would you like to complete a quick check-in today and share how you're feeling?",
        max_length=500,
    )


class FollowUpActionRequest(BaseModel):
    action: str  # complete | snooze | disable
    snooze_days: int = Field(default=2, ge=1, le=14)


class AnonymousSurveySubmitRequest(BaseModel):
    academic_pressure_rating: int = Field(ge=1, le=5)
    campus_environment_rating: int = Field(ge=1, le=5)
    support_availability_rating: int = Field(ge=1, le=5)
    needs_academic_mentoring: bool = False
    interested_in_peer_support: bool = False
    participates_in_campus_activities: bool = False
    most_needed_resource: str = Field(default="Academic mentoring", max_length=80)
    optional_feedback: str = Field(default="", max_length=1000)


class DatasetProfilePredictRequest(BaseModel):
    age: float = Field(default=20, ge=15, le=65)
    gender: str = Field(default="Male")
    city: str = Field(default="Unknown")
    profession: str = Field(default="Student")
    academic_pressure: float = Field(default=3, ge=0, le=5)
    work_pressure: float = Field(default=0, ge=0, le=5)
    cgpa: float = Field(default=7.5, ge=0, le=10)
    study_satisfaction: float = Field(default=3, ge=0, le=5)
    job_satisfaction: float = Field(default=0, ge=0, le=5)
    sleep_duration: str = Field(default="5-6 hours")
    dietary_habits: str = Field(default="Moderate")
    degree: str = Field(default="B.Tech")
    suicidal_thoughts: str = Field(default="No")
    work_study_hours: float = Field(default=6, ge=0, le=16)
    financial_stress: float = Field(default=2, ge=0, le=5)
    family_history: str = Field(default="No")


# ---------------------------------------------------------------------------
# Check-in & Assessment (Backward Compatible + Expanded)
# ---------------------------------------------------------------------------

def _serialize_checkin(row: MoodCheckin) -> dict:
    return {
        "id": row.id,
        "cadence": row.cadence,
        "mood": row.mood_label,
        "mood_label": row.mood_label,
        "mood_score": row.mood_score,
        "overwhelm": row.academic_pressure,
        "academic_pressure": row.academic_pressure,
        "stress_level": row.stress_level,
        "concentration": row.concentration,
        "connection": row.social_connection,
        "social_connection": row.social_connection,
        "sleep": row.sleep_quality,
        "sleep_quality": row.sleep_quality,
        "energy_level": row.energy_level,
        "study_life_balance": row.study_life_balance,
        "overall": row.overall_wellbeing,
        "overall_wellbeing": row.overall_wellbeing,
        "support_level": row.support_level,
        "well_being_score": row.well_being_score,
        "note": row.note,
        "checkin_date": row.checkin_date,
        "created_at": row.created_at.isoformat(),
    }


@router.post("/api/checkin")
def submit_checkin(
    data: CheckInRequest,
    user: dict = Depends(require_role("student")),
    db: Session = Depends(get_db),
):
    academic_pressure = float(data.academic_pressure if data.academic_pressure is not None else (data.overwhelm if data.overwhelm is not None else 3))
    stress_level = float(data.stress_level if data.stress_level is not None else academic_pressure)
    sleep_quality = float(data.sleep_quality if data.sleep_quality is not None else (data.sleep if data.sleep is not None else 3))
    social_conn = float(
        data.social_connection
        if data.social_connection is not None
        else (data.social_support if data.social_support is not None else (data.connection if data.connection is not None else 3))
    )
    overall = float(data.overall_wellbeing if data.overall_wellbeing is not None else (data.overall if data.overall is not None else 3))
    mood_score = float(data.mood if data.mood is not None else 3)
    concentration = float(data.concentration if data.concentration is not None else 3)
    energy = float(data.energy_level if data.energy_level is not None else sleep_quality)
    balance = float(data.study_life_balance if data.study_life_balance is not None else 3)
    mood_label = (data.mood_label or "Okay").strip() or "Okay"

    normalized = {
        "mood": mood_score,
        "academic_pressure": academic_pressure,
        "stress_level": stress_level,
        "sleep_quality": sleep_quality,
        "energy_level": energy,
        "study_life_balance": balance,
        "concentration": concentration,
        "social_connection": social_conn,
        "overall_wellbeing": overall,
        "mood_label": mood_label,
    }
    ml_result = compute_support_level(normalized)
    target_date_iso = date.today().isoformat()
    if data.checkin_date:
        try:
            target_date_iso = date.fromisoformat(data.checkin_date).isoformat()
        except ValueError:
            raise HTTPException(status_code=422, detail="Invalid check-in date format.")

    row = MoodCheckin(
        student_id=user["sub"],
        cadence="weekly" if data.cadence == "weekly" else "daily",
        mood_label=mood_label,
        mood_score=mood_score,
        academic_pressure=academic_pressure,
        stress_level=stress_level,
        sleep_quality=sleep_quality,
        energy_level=energy,
        study_life_balance=balance,
        concentration=concentration,
        social_connection=social_conn,
        overall_wellbeing=overall,
        support_level=ml_result["support_level"],
        well_being_score=ml_result["well_being_score"],
        note=(data.note or "").strip(),
        checkin_date=target_date_iso,
    )
    db.add(row)
    db.flush()

    assessment = Assessment(
        student_id=user["sub"],
        checkin_id=row.id,
        assessment_type=f"{row.cadence}_checkin",
        summary_text=ml_result["description"],
        support_level=ml_result["support_level"],
        well_being_score=ml_result["well_being_score"],
    )
    db.add(assessment)
    db.flush()

    for qk, ql, val in [
        ("mood", "Current mood", mood_score),
        ("academic_pressure", "Academic pressure", academic_pressure),
        ("stress_level", "Stress level", stress_level),
        ("sleep_quality", "Sleep quality", sleep_quality),
        ("energy_level", "Energy level", energy),
        ("study_life_balance", "Study-life balance", balance),
        ("concentration", "Focus & concentration", concentration),
        ("social_connection", "Social connection", social_conn),
        ("overall_wellbeing", "Overall well-being", overall),
    ]:
        db.add(
            AssessmentResponse(
                assessment_id=assessment.id,
                question_key=qk,
                question_label=ql,
                answer_value=str(val),
                numeric_score=float(val),
            )
        )

    concern_guess = "Academic pressure" if academic_pressure >= 4 else ("Sleep difficulties" if sleep_quality <= 2 else ("Loneliness" if social_conn <= 2 else "General well-being"))
    recs = generate_support_recommendations(
        db,
        student_id=user["sub"],
        concern=concern_guess,
        support_level=ml_result["support_level"],
        assessment=normalized,
        source_type="checkin",
    )

    record_journey_step(
        db,
        student_id=user["sub"],
        step_key="identify",
        title="Well-being check-in completed",
        detail=f"Mood: {mood_label} · Support need: {ml_result['support_level']} ({ml_result['well_being_score']}/5)",
        reference_type="checkin",
        reference_id=row.id,
    )
    record_journey_step(
        db,
        student_id=user["sub"],
        step_key="recommend",
        title=f"Support suggestions prepared ({concern_guess})",
        detail=f"Prepared {len(recs)} personalized resource suggestions.",
        reference_type="assessment",
        reference_id=assessment.id,
    )
    log_activity(db, user_id=user["sub"], actor_role="student", action="checkin_submitted", target_type="checkin", target_id=row.id)
    db.commit()

    return {
        "id": row.id,
        "received": normalized,
        **ml_result,
        "detailed_recommendations": recs,
        "message": "Check-in recorded successfully.",
        "disclaimer": "MindBridge does not diagnose mental-health conditions. Your responses suggest areas that may benefit from support.",
    }


@router.get("/api/checkins")
def list_checkins(limit: int = 50, user: dict = Depends(require_role("student")), db: Session = Depends(get_db)):
    rows = db.scalars(
        select(MoodCheckin)
        .where(MoodCheckin.student_id == user["sub"])
        .order_by(desc(MoodCheckin.created_at))
        .limit(min(limit, 200))
    ).all()
    return {"checkins": [_serialize_checkin(r) for r in rows]}


@router.put("/api/checkins/{checkin_id}")
def update_checkin(
    checkin_id: str,
    data: CheckInUpdateRequest,
    user: dict = Depends(require_role("student")),
    db: Session = Depends(get_db),
):
    row = db.get(MoodCheckin, checkin_id)
    if row is None or row.student_id != user["sub"]:
        raise HTTPException(status_code=404, detail="Mood entry not found.")

    if data.mood_label is not None:
        row.mood_label = data.mood_label.strip() or row.mood_label
    if data.mood_score is not None:
        row.mood_score = float(data.mood_score)
    if data.academic_pressure is not None:
        row.academic_pressure = float(data.academic_pressure)
    if data.stress_level is not None:
        row.stress_level = float(data.stress_level)
    if data.sleep_quality is not None:
        row.sleep_quality = float(data.sleep_quality)
    if data.energy_level is not None:
        row.energy_level = float(data.energy_level)
    if data.study_life_balance is not None:
        row.study_life_balance = float(data.study_life_balance)
    if data.concentration is not None:
        row.concentration = float(data.concentration)
    if data.social_connection is not None:
        row.social_connection = float(data.social_connection)
    if data.overall_wellbeing is not None:
        row.overall_wellbeing = float(data.overall_wellbeing)
    if data.note is not None:
        row.note = data.note.strip()

    ml_res = compute_support_level(
        {
            "mood": row.mood_score,
            "academic_pressure": row.academic_pressure,
            "stress_level": row.stress_level,
            "sleep_quality": row.sleep_quality,
            "energy_level": row.energy_level,
            "study_life_balance": row.study_life_balance,
            "concentration": row.concentration,
            "social_connection": row.social_connection,
            "overall_wellbeing": row.overall_wellbeing,
        }
    )
    row.support_level = ml_res["support_level"]
    row.well_being_score = ml_res["well_being_score"]
    db.commit()
    db.refresh(row)
    return {"checkin": _serialize_checkin(row)}


@router.delete("/api/checkins/{checkin_id}")
def delete_checkin(
    checkin_id: str,
    user: dict = Depends(require_role("student")),
    db: Session = Depends(get_db),
):
    row = db.get(MoodCheckin, checkin_id)
    if row is None or row.student_id != user["sub"]:
        raise HTTPException(status_code=404, detail="Mood entry not found.")
    db.delete(row)
    db.commit()
    return {"deleted": True, "id": checkin_id}


@router.post("/api/analyze")
def analyze(
    data: AnalyzeRequest,
    user: dict = Depends(require_role("student")),
    db: Session = Depends(get_db),
):
    nlp_result = classify_text(data.text)
    assessment = data.assessment or {}
    ml_result = compute_support_level(assessment)

    concern = nlp_result["concern"]
    support_level = ml_result["support_level"]

    seen = set()
    merged_recs = []
    for r in (nlp_result.get("recommendations", []) or []) + ml_result["recommendations"]:
        if r not in seen:
            seen.add(r)
            merged_recs.append(r)

    recs = generate_support_recommendations(
        db,
        student_id=user["sub"],
        concern=concern,
        support_level=support_level,
        assessment=assessment,
        source_type="reflection",
    )

    db.add(
        ModelPrediction(
            student_id=user["sub"],
            model_name="TF-IDF + Keyword Concern Classifier",
            prediction_source="nlp_tfidf",
            predicted_label=concern,
            probability=float(nlp_result["confidence"]),
            input_summary_json=json.dumps({"text_length": len(data.text)}),
            explanation_json=json.dumps({"matched_terms": nlp_result["matched_terms"], "explanation": nlp_result["explanation"]}),
        )
    )
    record_journey_step(
        db,
        student_id=user["sub"],
        step_key="understand",
        title=f"Reflection analyzed: {concern}",
        detail=nlp_result["explanation"],
        reference_type="nlp",
        reference_id=concern,
    )
    db.commit()

    sleep_val = float(assessment.get("sleep_quality", assessment.get("sleep", 3)) or 3)
    social_val = float(assessment.get("social_connection", assessment.get("social_support", assessment.get("connection", 3))) or 3)
    pressure_val = float(assessment.get("academic_pressure", assessment.get("overwhelm", 3)) or 3)

    return {
        "concern": concern,
        "confidence": nlp_result["confidence"],
        "low_confidence": nlp_result["low_confidence"],
        "rule_fallback_used": nlp_result["rule_fallback_used"],
        "matched_terms": nlp_result["matched_terms"],
        "explanation": nlp_result["explanation"],
        "available_categories": CONCERN_CATEGORIES,
        "observed_areas": nlp_result["observed_areas"],
        "crisis_detected": nlp_result["crisis_detected"],
        "safety_resources": nlp_result["safety_resources"],
        "support_level": support_level,
        "well_being_score": ml_result["well_being_score"],
        "description": ml_result["description"],
        "recommendations": merged_recs[:6],
        "detailed_recommendations": recs,
        "mood_overview": assessment.get("mood_label", "") or "Current emotional state",
        "strengths": [
            "You took time to reflect on how you are doing.",
            *(["Your sleep and recovery responses indicate a steady area."] if sleep_val >= 3 else []),
            *(["Your social connection response suggests support may already be available."] if social_val >= 3 else []),
        ],
        "support_areas": [
            x
            for x in [
                "Academic pressure" if pressure_val >= 4 else None,
                "Rest and sleep recovery" if sleep_val <= 2 else None,
                "Social connection" if social_val <= 2 else None,
            ]
            if x is not None
        ],
        "disclaimer": (
            "Your responses suggest areas that may benefit from support. "
            "MindBridge does not diagnose mental-health conditions."
        ),
    }


# ---------------------------------------------------------------------------
# Student Dashboard & Progress
# ---------------------------------------------------------------------------

@router.get("/api/student/dashboard")
def student_dashboard(user: dict = Depends(require_role("student")), db: Session = Depends(get_db)):
    student_id = user["sub"]
    profile = db.scalar(select(StudentProfile).where(StudentProfile.user_id == student_id))
    checkins = db.scalars(
        select(MoodCheckin).where(MoodCheckin.student_id == student_id).order_by(desc(MoodCheckin.created_at)).limit(30)
    ).all()
    today_iso = date.today().isoformat()
    today_checkin = next((c for c in checkins if c.checkin_date == today_iso), None)

    # Weekly trend (last 4 buckets or check-ins)
    recent_asc = list(reversed(checkins[:14]))
    trend_points = [
        {
            "date": c.checkin_date,
            "wellbeing": round(c.well_being_score, 2),
            "stress": round(c.stress_level, 2),
            "academic_pressure": round(c.academic_pressure, 2),
            "mood": c.mood_label,
        }
        for c in recent_asc
    ]

    appointments = db.scalars(
        select(Appointment)
        .where(
            Appointment.student_id == student_id,
            Appointment.status.in_(["REQUESTED", "CONFIRMED", "RESCHEDULE_REQUESTED"]),
            Appointment.preferred_date >= today_iso,
        )
        .order_by(Appointment.preferred_date)
        .limit(5)
    ).all()

    recs = db.scalars(
        select(Recommendation).where(Recommendation.student_id == student_id).order_by(desc(Recommendation.created_at)).limit(4)
    ).all()
    if not recs:
        default_res = db.scalars(select(SupportResource).where(SupportResource.is_active.is_(True)).limit(3)).all()
        recommended_resources = [
            {"id": r.id, "title": r.title, "category": r.category, "reason": r.description, "duration": r.duration}
            for r in default_res
        ]
    else:
        recommended_resources = [
            {
                "id": r.resource_id or r.id,
                "title": r.title,
                "category": r.target_category,
                "reason": r.reason,
                "completed": r.completed,
            }
            for r in recs
        ]

    goals = db.scalars(select(StudentGoal).where(StudentGoal.student_id == student_id).order_by(desc(StudentGoal.created_at)).limit(4)).all()
    campus_events = recommend_campus_activities(db, student_id)[:3]
    due_followups = db.scalars(
        select(FollowUp).where(FollowUp.student_id == student_id, FollowUp.status == "pending")
    ).all()

    return {
        "profile": {
            "name": user["name"],
            "email": user["email"],
            "usn": profile.usn if profile else "",
            "department": profile.department if profile else "",
            "year_of_study": profile.year_of_study if profile else 1,
            "semester": profile.semester if profile else 1,
            "section": profile.section if profile else "A",
        },
        "today_checked_in": today_checkin is not None,
        "latest_checkin": _serialize_checkin(checkins[0]) if checkins else None,
        "stats": {
            "total_checkins": len(checkins),
            "current_support_level": checkins[0].support_level if checkins else "Not assessed",
            "latest_wellbeing": round(checkins[0].well_being_score, 1) if checkins else None,
            "active_goals": sum(1 for g in goals if g.status == "active"),
        },
        "trend_points": trend_points,
        "recent_checkins": [_serialize_checkin(c) for c in checkins[:5]],
        "upcoming_appointments": [
            {
                "id": a.id,
                "counselor": a.counselor_name,
                "preferred_date": a.preferred_date,
                "preferred_time": a.preferred_time,
                "mode": a.mode,
                "status": a.status,
            }
            for a in appointments
        ],
        "recommended_resources": recommended_resources,
        "campus_events": campus_events,
        "goals": [
            {
                "id": g.id,
                "title": g.title,
                "category": g.category,
                "target_count": g.target_count,
                "current_count": g.current_count,
                "status": g.status,
            }
            for g in goals
        ],
        "pending_followups": [
            {
                "id": f.id,
                "prompt_message": f.prompt_message,
                "due_date": f.due_date,
                "frequency": f.frequency,
            }
            for f in due_followups
        ],
    }


@router.get("/api/student/progress")
def student_progress(
    range: str = "30d",
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
    user: dict = Depends(require_role("student")),
    db: Session = Depends(get_db),
):
    student_id = user["sub"]
    today = date.today()

    if range == "7d":
        start_iso = (today - timedelta(days=7)).isoformat()
        end_iso = today.isoformat()
    elif range == "3m":
        start_iso = (today - timedelta(days=90)).isoformat()
        end_iso = today.isoformat()
    elif range == "custom" and start_date and end_date:
        start_iso, end_iso = start_date, end_date
    else:
        start_iso = (today - timedelta(days=30)).isoformat()
        end_iso = today.isoformat()

    checkins = db.scalars(
        select(MoodCheckin)
        .where(
            MoodCheckin.student_id == student_id,
            MoodCheckin.checkin_date >= start_iso,
            MoodCheckin.checkin_date <= end_iso,
        )
        .order_by(MoodCheckin.checkin_date, MoodCheckin.created_at)
    ).all()

    reflections = db.scalars(
        select(StudentReflection)
        .where(StudentReflection.student_id == student_id)
        .order_by(desc(StudentReflection.created_at))
    ).all()

    # Build daily mood calendar entries
    calendar_days: dict[str, dict] = {}
    for c in checkins:
        calendar_days[c.checkin_date] = {
            "id": c.id,
            "date": c.checkin_date,
            "mood": c.mood_label,
            "mood_score": c.mood_score,
            "well_being_score": c.well_being_score,
            "stress_level": c.stress_level,
            "academic_pressure": c.academic_pressure,
            "sleep_quality": c.sleep_quality,
            "support_level": c.support_level,
            "note": c.note,
            "reflection_preview": None,
        }
    for r in reflections:
        r_date = r.created_at.date().isoformat()
        if r_date in calendar_days and not calendar_days[r_date]["reflection_preview"]:
            calendar_days[r_date]["reflection_preview"] = r.content[:140]
        elif r_date not in calendar_days and start_iso <= r_date <= end_iso:
            calendar_days[r_date] = {
                "date": r_date,
                "mood": r.mood_tag or "Reflected",
                "well_being_score": None,
                "stress_level": None,
                "academic_pressure": None,
                "support_level": None,
                "note": "",
                "reflection_preview": r.content[:140],
            }

    # Weekly bucket aggregates
    weekly_map: dict[str, list[MoodCheckin]] = {}
    for c in checkins:
        d = date.fromisoformat(c.checkin_date)
        iso_year, iso_week, _ = d.isocalendar()
        wk = f"{iso_year}-W{iso_week:02d}"
        weekly_map.setdefault(wk, []).append(c)

    weekly_trends = []
    for wk, items in sorted(weekly_map.items()):
        weekly_trends.append(
            {
                "week": wk,
                "wellbeing": round(sum(i.well_being_score for i in items) / len(items), 2),
                "stress": round(sum(i.stress_level for i in items) / len(items), 2),
                "academic_pressure": round(sum(i.academic_pressure for i in items) / len(items), 2),
                "checkins": len(items),
            }
        )

    completed_resources = db.scalars(
        select(Recommendation).where(Recommendation.student_id == student_id, Recommendation.completed.is_(True))
    ).all()
    vibes_logs = db.scalars(
        select(VibesActivityLog).where(VibesActivityLog.student_id == student_id).order_by(desc(VibesActivityLog.created_at)).limit(20)
    ).all()
    goals = db.scalars(select(StudentGoal).where(StudentGoal.student_id == student_id)).all()
    sessions = db.scalars(
        select(Appointment)
        .where(Appointment.student_id == student_id, Appointment.status == "COMPLETED")
        .order_by(desc(Appointment.preferred_date))
    ).all()

    return {
        "range": range,
        "start_date": start_iso,
        "end_date": end_iso,
        "summary": {
            "total_checkins": len(checkins),
            "avg_wellbeing": round(sum(c.well_being_score for c in checkins) / len(checkins), 2) if checkins else None,
            "avg_stress": round(sum(c.stress_level for c in checkins) / len(checkins), 2) if checkins else None,
            "avg_academic_pressure": round(sum(c.academic_pressure for c in checkins) / len(checkins), 2) if checkins else None,
            "completed_activities": len(completed_resources) + len(vibes_logs),
            "completed_sessions": len(sessions),
        },
        "daily_series": [
            {
                "date": c.checkin_date,
                "wellbeing": round(c.well_being_score, 2),
                "stress": round(c.stress_level, 2),
                "academic_pressure": round(c.academic_pressure, 2),
                "mood": c.mood_label,
            }
            for c in checkins
        ],
        "weekly_trends": weekly_trends,
        "calendar_days": list(calendar_days.values()),
        "recent_checkins": [_serialize_checkin(c) for c in reversed(checkins[-10:])],
        "completed_vibes": [
            {
                "id": v.id,
                "activity_type": v.activity_type,
                "title": v.title,
                "duration_minutes": v.duration_minutes,
                "created_at": v.created_at.isoformat(),
            }
            for v in vibes_logs
        ],
        "goals": [
            {
                "id": g.id,
                "title": g.title,
                "category": g.category,
                "target_count": g.target_count,
                "current_count": g.current_count,
                "status": g.status,
            }
            for g in goals
        ],
        "support_sessions": [
            {
                "id": s.id,
                "counselor": s.counselor_name,
                "date": s.preferred_date,
                "time": s.preferred_time,
                "reason": s.reason,
            }
            for s in sessions
        ],
    }


# ---------------------------------------------------------------------------
# Private Reflections (Express Yourself CRUD)
# ---------------------------------------------------------------------------

def _serialize_reflection(r: StudentReflection) -> dict:
    return {
        "id": r.id,
        "title": r.title,
        "content": r.content,
        "mood_tag": r.mood_tag,
        "selected_category": r.selected_category,
        "nlp_concern": r.nlp_concern,
        "nlp_confidence": r.nlp_confidence,
        "observed_areas": json.loads(r.observed_areas_json or "[]"),
        "explanation": r.explanation,
        "low_confidence": r.low_confidence,
        "crisis_flagged": r.crisis_flagged,
        "is_shared_with_counsellor": r.is_shared_with_counsellor,
        "created_at": r.created_at.isoformat(),
        "updated_at": r.updated_at.isoformat(),
    }


@router.get("/api/student/reflections")
def list_reflections(user: dict = Depends(require_role("student")), db: Session = Depends(get_db)):
    rows = db.scalars(
        select(StudentReflection)
        .where(StudentReflection.student_id == user["sub"])
        .order_by(desc(StudentReflection.created_at))
    ).all()
    return {"reflections": [_serialize_reflection(r) for r in rows]}


@router.post("/api/student/reflections", status_code=201)
def create_reflection(
    data: ReflectionCreateRequest,
    user: dict = Depends(require_role("student")),
    db: Session = Depends(get_db),
):
    nlp_res = classify_text(data.content)
    final_category = data.selected_category.strip() or nlp_res["concern"]

    row = StudentReflection(
        student_id=user["sub"],
        title=data.title.strip() or "Personal reflection",
        content=data.content.strip(),
        mood_tag=data.mood_tag.strip(),
        selected_category=final_category,
        nlp_concern=nlp_res["concern"],
        nlp_confidence=nlp_res["confidence"],
        observed_areas_json=json.dumps(nlp_res["observed_areas"]),
        explanation=nlp_res["explanation"],
        low_confidence=nlp_res["low_confidence"],
        crisis_flagged=nlp_res["crisis_detected"],
        is_shared_with_counsellor=data.is_shared_with_counsellor,
    )
    db.add(row)
    db.flush()

    record_journey_step(
        db,
        student_id=user["sub"],
        step_key="understand",
        title=f"Saved reflection ({final_category})",
        detail=nlp_res["explanation"],
        reference_type="reflection",
        reference_id=row.id,
    )
    db.commit()
    db.refresh(row)
    return {
        "reflection": _serialize_reflection(row),
        "nlp": nlp_res,
    }


@router.put("/api/student/reflections/{reflection_id}")
def update_reflection(
    reflection_id: str,
    data: ReflectionUpdateRequest,
    user: dict = Depends(require_role("student")),
    db: Session = Depends(get_db),
):
    row = db.get(StudentReflection, reflection_id)
    if row is None or row.student_id != user["sub"]:
        raise HTTPException(status_code=404, detail="Reflection not found.")

    if data.title is not None:
        row.title = data.title.strip() or "Personal reflection"
    if data.content is not None:
        row.content = data.content.strip()
        nlp_res = classify_text(row.content)
        row.nlp_concern = nlp_res["concern"]
        row.nlp_confidence = nlp_res["confidence"]
        row.observed_areas_json = json.dumps(nlp_res["observed_areas"])
        row.explanation = nlp_res["explanation"]
        row.low_confidence = nlp_res["low_confidence"]
        row.crisis_flagged = nlp_res["crisis_detected"]
        if not data.selected_category:
            row.selected_category = nlp_res["concern"]
    if data.mood_tag is not None:
        row.mood_tag = data.mood_tag.strip()
    if data.selected_category is not None:
        row.selected_category = data.selected_category.strip()
    if data.is_shared_with_counsellor is not None:
        row.is_shared_with_counsellor = data.is_shared_with_counsellor

    db.commit()
    db.refresh(row)
    return {"reflection": _serialize_reflection(row)}


@router.delete("/api/student/reflections/{reflection_id}")
def delete_reflection(
    reflection_id: str,
    user: dict = Depends(require_role("student")),
    db: Session = Depends(get_db),
):
    row = db.get(StudentReflection, reflection_id)
    if row is None or row.student_id != user["sub"]:
        raise HTTPException(status_code=404, detail="Reflection not found.")
    db.delete(row)
    db.commit()
    return {"deleted": True, "id": reflection_id}


# ---------------------------------------------------------------------------
# Goals, Support Resources & Support Journey
# ---------------------------------------------------------------------------

@router.get("/api/student/goals")
def list_goals(user: dict = Depends(require_role("student")), db: Session = Depends(get_db)):
    rows = db.scalars(
        select(StudentGoal).where(StudentGoal.student_id == user["sub"]).order_by(desc(StudentGoal.created_at))
    ).all()
    return {
        "goals": [
            {
                "id": g.id,
                "title": g.title,
                "category": g.category,
                "target_count": g.target_count,
                "current_count": g.current_count,
                "status": g.status,
                "created_at": g.created_at.isoformat(),
            }
            for g in rows
        ]
    }


@router.post("/api/student/goals", status_code=201)
def create_goal(data: GoalCreateRequest, user: dict = Depends(require_role("student")), db: Session = Depends(get_db)):
    g = StudentGoal(
        student_id=user["sub"],
        title=data.title.strip(),
        category=data.category.strip(),
        target_count=data.target_count,
    )
    db.add(g)
    db.commit()
    db.refresh(g)
    return {
        "goal": {
            "id": g.id,
            "title": g.title,
            "category": g.category,
            "target_count": g.target_count,
            "current_count": g.current_count,
            "status": g.status,
        }
    }


@router.patch("/api/student/goals/{goal_id}")
def update_goal(
    goal_id: str,
    data: GoalUpdateRequest,
    user: dict = Depends(require_role("student")),
    db: Session = Depends(get_db),
):
    g = db.get(StudentGoal, goal_id)
    if g is None or g.student_id != user["sub"]:
        raise HTTPException(status_code=404, detail="Goal not found.")
    if data.current_count is not None:
        g.current_count = data.current_count
        if g.current_count >= g.target_count:
            g.status = "completed"
    if data.status in {"active", "completed"}:
        g.status = data.status
    db.commit()
    return {
        "goal": {
            "id": g.id,
            "title": g.title,
            "category": g.category,
            "target_count": g.target_count,
            "current_count": g.current_count,
            "status": g.status,
        }
    }


@router.delete("/api/student/goals/{goal_id}")
def delete_goal(goal_id: str, user: dict = Depends(require_role("student")), db: Session = Depends(get_db)):
    g = db.get(StudentGoal, goal_id)
    if g is None or g.student_id != user["sub"]:
        raise HTTPException(status_code=404, detail="Goal not found.")
    db.delete(g)
    db.commit()
    return {"deleted": True}


@router.get("/api/student/support")
def list_support_resources(user: dict = Depends(require_role("student")), db: Session = Depends(get_db)):
    resources = db.scalars(select(SupportResource).where(SupportResource.is_active.is_(True))).all()
    recs = db.scalars(
        select(Recommendation).where(Recommendation.student_id == user["sub"]).order_by(desc(Recommendation.created_at))
    ).all()
    rec_by_res: dict[str, Recommendation] = {}
    for rec in recs:
        if rec.resource_id and rec.resource_id not in rec_by_res:
            rec_by_res[rec.resource_id] = rec

    return {
        "resources": [
            {
                "id": r.id,
                "title": r.title,
                "category": r.category,
                "concern_tags": json.loads(r.concern_tags_json or "[]"),
                "resource_type": r.resource_type,
                "duration": r.duration,
                "description": r.description,
                "steps": json.loads(r.steps_json or "[]"),
                "external_url": r.external_url,
                "why_suggested": rec_by_res[r.id].reason if r.id in rec_by_res else "",
                "saved": rec_by_res[r.id].saved if r.id in rec_by_res else False,
                "completed": rec_by_res[r.id].completed if r.id in rec_by_res else False,
            }
            for r in resources
        ]
    }


@router.post("/api/student/support/{resource_id}/toggle")
def toggle_support_resource(
    resource_id: str,
    action: str = "complete",  # save | complete
    user: dict = Depends(require_role("student")),
    db: Session = Depends(get_db),
):
    res = db.get(SupportResource, resource_id)
    if res is None:
        raise HTTPException(status_code=404, detail="Support resource not found.")

    rec = db.scalar(
        select(Recommendation)
        .where(Recommendation.student_id == user["sub"], Recommendation.resource_id == resource_id)
        .order_by(desc(Recommendation.created_at))
    )
    if rec is None:
        rec = Recommendation(
            student_id=user["sub"],
            resource_id=res.id,
            source_type="student_selected",
            concern_category="General well-being",
            title=res.title,
            target_category=res.category,
            reason=f"Selected by you from {res.category} resources.",
            accepted=True,
        )
        db.add(rec)

    if action == "save":
        rec.saved = not rec.saved
        rec.accepted = True
    else:
        rec.completed = not rec.completed
        rec.accepted = True
        if rec.completed:
            record_journey_step(
                db,
                student_id=user["sub"],
                step_key="support",
                title=f"Completed support resource: {res.title}",
                detail=f"Category: {res.category}",
                reference_type="resource",
                reference_id=res.id,
            )

    db.commit()
    return {"resource_id": res.id, "saved": rec.saved, "completed": rec.completed}


@router.get("/api/student/journey")
def get_support_journey(user: dict = Depends(require_role("student")), db: Session = Depends(get_db)):
    events = db.scalars(
        select(SupportJourneyEvent)
        .where(SupportJourneyEvent.student_id == user["sub"])
        .order_by(desc(SupportJourneyEvent.created_at))
        .limit(60)
    ).all()
    return {
        "events": [
            {
                "id": e.id,
                "step_key": e.step_key,
                "title": e.title,
                "detail": e.detail,
                "reference_type": e.reference_type,
                "reference_id": e.reference_id,
                "created_at": e.created_at.isoformat(),
            }
            for e in events
        ]
    }


@router.post("/api/student/journey", status_code=201)
def add_journey_event(
    data: JourneyActionRequest,
    user: dict = Depends(require_role("student")),
    db: Session = Depends(get_db),
):
    record_journey_step(
        db,
        student_id=user["sub"],
        step_key=data.step_key,
        title=data.title.strip(),
        detail=data.detail.strip(),
        reference_type=data.reference_type,
        reference_id=data.reference_id,
    )
    db.commit()
    return {"recorded": True}


# ---------------------------------------------------------------------------
# MindBridge Vibes & Music
# ---------------------------------------------------------------------------

@router.get("/api/student/vibes/activities")
def list_vibes_activities(user: dict = Depends(require_role("student")), db: Session = Depends(get_db)):
    logs = db.scalars(
        select(VibesActivityLog)
        .where(VibesActivityLog.student_id == user["sub"])
        .order_by(desc(VibesActivityLog.created_at))
        .limit(30)
    ).all()
    return {
        "activities": [
            {
                "id": a.id,
                "activity_type": a.activity_type,
                "title": a.title,
                "duration_minutes": a.duration_minutes,
                "notes": a.notes,
                "created_at": a.created_at.isoformat(),
            }
            for a in logs
        ]
    }


@router.post("/api/student/vibes/activities", status_code=201)
def log_vibes_activity(
    data: VibesLogRequest,
    user: dict = Depends(require_role("student")),
    db: Session = Depends(get_db),
):
    row = VibesActivityLog(
        student_id=user["sub"],
        activity_type=data.activity_type.strip(),
        title=data.title.strip(),
        duration_minutes=data.duration_minutes,
        notes=data.notes.strip(),
    )
    db.add(row)
    db.flush()
    record_journey_step(
        db,
        student_id=user["sub"],
        step_key="support",
        title=f"Completed Vibes activity: {row.title}",
        detail=f"{row.activity_type} · {row.duration_minutes} min",
        reference_type="vibes",
        reference_id=row.id,
    )
    db.commit()
    return {"id": row.id, "title": row.title, "activity_type": row.activity_type, "duration_minutes": row.duration_minutes}


@router.put("/api/music/preferences")
def save_music_preferences(
    data: MusicPreferencesRequest,
    user: dict = Depends(require_role("student")),
    db: Session = Depends(get_db),
):
    languages = [lang for lang in data.languages if lang in LANGUAGES] or ["Any"]
    genres = data.genres[:20] or ["Any"]
    pref = db.get(MusicPreference, user["sub"])
    if pref is None:
        pref = MusicPreference(student_id=user["sub"])
        db.add(pref)
    pref.languages_json = json.dumps(languages)
    pref.genres_json = json.dumps(genres)
    db.commit()
    return {"languages": languages, "genres": genres}


@router.get("/api/music/preferences")
def get_music_preferences(user: dict = Depends(require_role("student")), db: Session = Depends(get_db)):
    pref = db.get(MusicPreference, user["sub"])
    if pref is None:
        return {"languages": ["Any"], "genres": ["Any"], "favorites": []}
    return {
        "languages": json.loads(pref.languages_json or '["Any"]'),
        "genres": json.loads(pref.genres_json or '["Any"]'),
        "favorites": json.loads(pref.favorites_json or "[]"),
    }


@router.put("/api/music/favorites")
def save_music_favorites(
    data: MusicFavoritesRequest,
    user: dict = Depends(require_role("student")),
    db: Session = Depends(get_db),
):
    pref = db.get(MusicPreference, user["sub"])
    if pref is None:
        pref = MusicPreference(student_id=user["sub"])
        db.add(pref)
    pref.favorites_json = json.dumps(data.favorites[:100])
    db.commit()
    return {"favorites": json.loads(pref.favorites_json)}


@router.post("/api/music/recommendations")
def music_recommendations(
    data: MusicRecommendationsRequest,
    user: dict = Depends(require_role("student")),
):
    return {
        "recommendations": recommend(
            mood=data.mood,
            languages=data.languages,
            limit=data.limit,
            surprise=data.surprise,
        )
    }


# ---------------------------------------------------------------------------
# Smart Campus Activity Matching & Interests (Privacy-Separated)
# ---------------------------------------------------------------------------

@router.get("/api/student/interests")
def get_student_interests(user: dict = Depends(require_role("student")), db: Session = Depends(get_db)):
    rows = db.scalars(select(StudentInterest).where(StudentInterest.student_id == user["sub"])).all()
    interests = [r.interest for r in rows if r.interest and r.interest != "__prefs__"]
    saved_ids: list[str] = []
    for r in rows:
        for eid in json.loads(r.saved_event_ids_json or "[]"):
            if eid not in saved_ids:
                saved_ids.append(eid)
    return {"interests": interests, "saved_event_ids": saved_ids}


@router.put("/api/student/interests")
def update_student_interests(
    data: InterestsUpdateRequest,
    user: dict = Depends(require_role("student")),
    db: Session = Depends(get_db),
):
    existing = db.scalars(select(StudentInterest).where(StudentInterest.student_id == user["sub"])).all()
    hidden_ids: list[str] = []
    saved_ids: list[str] = []
    for row in existing:
        hidden_ids.extend(json.loads(row.hidden_event_ids_json or "[]"))
        saved_ids.extend(json.loads(row.saved_event_ids_json or "[]"))
        db.delete(row)
    db.flush()

    clean_interests = sorted({i.strip() for i in data.interests if i.strip()})[:15]
    if not clean_interests:
        db.add(
            StudentInterest(
                student_id=user["sub"],
                interest="__prefs__",
                hidden_event_ids_json=json.dumps(sorted(set(hidden_ids))),
                saved_event_ids_json=json.dumps(sorted(set(saved_ids))),
            )
        )
    else:
        for idx, interest in enumerate(clean_interests):
            db.add(
                StudentInterest(
                    student_id=user["sub"],
                    interest=interest,
                    hidden_event_ids_json=json.dumps(sorted(set(hidden_ids)) if idx == 0 else []),
                    saved_event_ids_json=json.dumps(sorted(set(saved_ids)) if idx == 0 else []),
                )
            )
    db.commit()
    return {"interests": clean_interests}


@router.get("/api/student/campus/recommendations")
def get_campus_recommendations(user: dict = Depends(require_role("student")), db: Session = Depends(get_db)):
    return {"recommendations": recommend_campus_activities(db, user["sub"])}


def _ensure_pref_row(db: Session, student_id: str) -> StudentInterest:
    rows = db.scalars(select(StudentInterest).where(StudentInterest.student_id == student_id)).all()
    if rows:
        return rows[0]
    row = StudentInterest(student_id=student_id, interest="__prefs__")
    db.add(row)
    db.flush()
    return row


@router.post("/api/student/campus/events/{event_id}/hide")
def hide_recommended_event(event_id: str, user: dict = Depends(require_role("student")), db: Session = Depends(get_db)):
    row = _ensure_pref_row(db, user["sub"])
    hidden = set(json.loads(row.hidden_event_ids_json or "[]"))
    hidden.add(event_id)
    row.hidden_event_ids_json = json.dumps(sorted(hidden))
    db.commit()
    return {"hidden": True, "event_id": event_id}


@router.post("/api/student/campus/events/{event_id}/save")
def toggle_save_event(event_id: str, user: dict = Depends(require_role("student")), db: Session = Depends(get_db)):
    row = _ensure_pref_row(db, user["sub"])
    saved = set(json.loads(row.saved_event_ids_json or "[]"))
    if event_id in saved:
        saved.remove(event_id)
        is_saved = False
    else:
        saved.add(event_id)
        is_saved = True
    row.saved_event_ids_json = json.dumps(sorted(saved))
    db.commit()
    return {"saved": is_saved, "event_id": event_id}


# ---------------------------------------------------------------------------
# Smart Follow-ups & Student-Visible Support Plans
# ---------------------------------------------------------------------------

@router.get("/api/student/followups")
def list_student_followups(user: dict = Depends(require_role("student")), db: Session = Depends(get_db)):
    rows = db.scalars(
        select(FollowUp).where(FollowUp.student_id == user["sub"]).order_by(desc(FollowUp.created_at))
    ).all()
    return {
        "followups": [
            {
                "id": f.id,
                "source": f.source,
                "prompt_message": f.prompt_message,
                "frequency": f.frequency,
                "due_date": f.due_date,
                "snoozed_until": f.snoozed_until,
                "status": f.status,
                "created_at": f.created_at.isoformat(),
            }
            for f in rows
        ]
    }


@router.post("/api/student/followups", status_code=201)
def create_student_followup(
    data: FollowUpCreateRequest,
    user: dict = Depends(require_role("student")),
    db: Session = Depends(get_db),
):
    due = data.due_date or (date.today() + timedelta(days=3)).isoformat()
    f = FollowUp(
        student_id=user["sub"],
        source="student_opt_in",
        prompt_message=data.prompt_message.strip(),
        frequency=data.frequency,
        due_date=due,
        status="disabled" if data.frequency == "disabled" else "pending",
    )
    db.add(f)
    db.flush()
    record_journey_step(
        db,
        student_id=user["sub"],
        step_key="followup",
        title=f"Follow-up reminder scheduled ({data.frequency})",
        detail=f"Scheduled for {due}",
        reference_type="followup",
        reference_id=f.id,
    )
    db.commit()
    return {"id": f.id, "due_date": f.due_date, "frequency": f.frequency, "status": f.status}


@router.patch("/api/student/followups/{followup_id}")
def act_on_followup(
    followup_id: str,
    data: FollowUpActionRequest,
    user: dict = Depends(require_role("student")),
    db: Session = Depends(get_db),
):
    f = db.get(FollowUp, followup_id)
    if f is None or f.student_id != user["sub"]:
        raise HTTPException(status_code=404, detail="Follow-up not found.")
    if data.action == "complete":
        f.status = "completed"
        f.completed_at = datetime.now(timezone.utc)
        record_journey_step(
            db,
            student_id=user["sub"],
            step_key="followup",
            title="Completed follow-up check-in",
            detail=f.prompt_message,
            reference_type="followup",
            reference_id=f.id,
        )
    elif data.action == "snooze":
        f.status = "snoozed"
        f.snoozed_until = (date.today() + timedelta(days=data.snooze_days)).isoformat()
        f.due_date = f.snoozed_until
    elif data.action == "disable":
        f.status = "disabled"
        f.frequency = "disabled"
    else:
        raise HTTPException(status_code=422, detail="Invalid follow-up action.")
    db.commit()
    return {"id": f.id, "status": f.status, "due_date": f.due_date}


@router.get("/api/student/support-plans")
def list_student_support_plans(user: dict = Depends(require_role("student")), db: Session = Depends(get_db)):
    plans = db.scalars(
        select(SupportPlan).where(SupportPlan.student_id == user["sub"]).order_by(desc(SupportPlan.created_at))
    ).all()
    counsellors = {u.id: u.name for u in db.scalars(select(User).where(User.role == "counsellor")).all()}
    return {
        "support_plans": [
            {
                "id": p.id,
                "title": p.title,
                "counsellor_name": counsellors.get(p.counsellor_id, "Campus Counsellor"),
                "summary": p.student_visible_summary,
                "suggested_activities": json.loads(p.suggested_activities_json or "[]"),
                "goals": json.loads(p.goals_json or "[]"),
                "academic_referrals": p.academic_referrals,
                "peer_recommendations": p.peer_recommendations,
                "checkin_cadence": p.checkin_cadence,
                "outcome_notes": p.outcome_notes,
                "status": p.status,
                "created_at": p.created_at.isoformat(),
            }
            for p in plans
        ]
    }


@router.get("/api/student/announcements")
def list_student_club_announcements(user: dict = Depends(require_role("student")), db: Session = Depends(get_db)):
    joined_club_ids = {
        m.club_id
        for m in db.scalars(
            select(ClubMembership).where(ClubMembership.student_id == user["sub"], ClubMembership.status == "approved")
        ).all()
    }
    registered_event_ids = {
        r.event_id
        for r in db.scalars(
            select(EventRegistration).where(
                EventRegistration.student_id == user["sub"],
                EventRegistration.status.in_(["registered", "attended"]),
            )
        ).all()
    }
    clubs = {c.id: c.name for c in db.scalars(select(Club).where(Club.status == "approved")).all()}
    anns = db.scalars(select(ClubAnnouncement).order_by(desc(ClubAnnouncement.created_at)).limit(40)).all()
    visible = []
    for a in anns:
        if a.club_id not in clubs:
            continue
        if a.audience == "event_participants":
            if a.event_id not in registered_event_ids and a.club_id not in joined_club_ids:
                continue
        else:
            if a.club_id not in joined_club_ids:
                continue
        visible.append(
            {
                "id": a.id,
                "club_id": a.club_id,
                "club_name": clubs[a.club_id],
                "title": a.title,
                "message": a.message,
                "audience": a.audience,
                "created_at": a.created_at.isoformat(),
            }
        )
    return {"announcements": visible}


# ---------------------------------------------------------------------------
# Anonymous Well-being Pulse (Strict Anonymity)
# ---------------------------------------------------------------------------

@router.get("/api/surveys/active")
def get_active_survey(user: dict = Depends(require_role("student", "admin")), db: Session = Depends(get_db)):
    survey = db.scalar(select(AnonymousSurvey).where(AnonymousSurvey.is_active.is_(True)))
    if survey is None:
        return {"survey": None}
    return {
        "survey": {
            "id": survey.id,
            "title": survey.title,
            "description": survey.description,
            "privacy_notice": (
                "Your responses are stored completely separately from your student account and identity. "
                "This survey is not an emergency channel."
            ),
        }
    }


@router.post("/api/surveys/{survey_id}/respond", status_code=201)
def submit_anonymous_survey(
    survey_id: str,
    data: AnonymousSurveySubmitRequest,
    user: dict = Depends(require_role("student")),
    db: Session = Depends(get_db),
):
    survey = db.get(AnonymousSurvey, survey_id)
    if survey is None or not survey.is_active:
        raise HTTPException(status_code=404, detail="Active survey not found.")

    # Intentionally DO NOT store user["sub"] anywhere in AnonymousSurveyResponse!
    db.add(
        AnonymousSurveyResponse(
            survey_id=survey.id,
            academic_pressure_rating=data.academic_pressure_rating,
            campus_environment_rating=data.campus_environment_rating,
            support_availability_rating=data.support_availability_rating,
            needs_academic_mentoring=data.needs_academic_mentoring,
            interested_in_peer_support=data.interested_in_peer_support,
            participates_in_campus_activities=data.participates_in_campus_activities,
            most_needed_resource=data.most_needed_resource.strip(),
            optional_feedback=data.optional_feedback.strip(),
            submitted_date=date.today().isoformat(),
        )
    )
    db.commit()
    return {"message": "Thank you! Your anonymous pulse response has been recorded without any identifying link."}


# ---------------------------------------------------------------------------
# Dataset ML Research Demonstration Endpoints
# ---------------------------------------------------------------------------

@router.get("/api/ml/model-info")
def ml_model_info():
    summary = get_model_evaluation_summary()
    if summary is None:
        return {"available": False, "message": "Model evaluation metrics have not been generated yet."}
    return {"available": True, **summary}


@router.post("/api/ml/predict-dataset-profile")
def ml_predict_dataset_profile(
    data: DatasetProfilePredictRequest,
    user: dict = Depends(require_role("student", "counsellor", "admin")),
    db: Session = Depends(get_db),
):
    try:
        result = predict_dataset_profile(data.model_dump())
    except FileNotFoundError as exc:
        raise HTTPException(status_code=503, detail=str(exc))

    db.add(
        ModelPrediction(
            student_id=user["sub"] if user["role"] == "student" else None,
            model_name=result["model_name"],
            prediction_source="dataset_ml",
            predicted_label=result["support_need_tier"],
            probability=result["risk_probability"],
            input_summary_json=json.dumps({"academic_pressure": data.academic_pressure, "sleep_duration": data.sleep_duration}),
            explanation_json=json.dumps({"factors": result["contributing_factors"]}),
        )
    )
    db.commit()
    return result
