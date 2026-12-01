import json
from datetime import date
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.campus import Club, Event, EventRegistration, StudentInterest
from app.models.users import StudentProfile
from app.models.wellbeing import (
    Recommendation,
    SupportJourneyEvent,
    SupportResource,
)


def record_journey_step(
    db: Session,
    *,
    student_id: str,
    step_key: str,
    title: str,
    detail: str = "",
    reference_type: str = "",
    reference_id: str = "",
):
    db.add(
        SupportJourneyEvent(
            student_id=student_id,
            step_key=step_key,
            title=title,
            detail=detail,
            reference_type=reference_type,
            reference_id=reference_id,
        )
    )


def generate_support_recommendations(
    db: Session,
    *,
    student_id: str,
    concern: str,
    support_level: str,
    assessment: dict | None = None,
    source_type: str = "checkin",
) -> list[dict]:
    assessment = assessment or {}
    all_resources = db.scalars(select(SupportResource).where(SupportResource.is_active.is_(True))).all()

    sleep_val = float(assessment.get("sleep_quality", assessment.get("sleep", 3)) or 3)
    pressure_val = float(assessment.get("academic_pressure", assessment.get("overwhelm", 3)) or 3)
    social_val = float(assessment.get("social_connection", assessment.get("social_support", assessment.get("connection", 3))) or 3)

    scored: list[tuple[int, SupportResource, str]] = []
    for res in all_resources:
        tags = json.loads(res.concern_tags_json or "[]")
        score = 0
        reasons: list[str] = []

        if concern and concern in tags:
            score += 4
            reasons.append(f"Matches your current focus on {concern}")
        if pressure_val >= 4 and res.category == "academic":
            score += 3
            reasons.append("Helps structure heavy academic workload")
        if sleep_val <= 2 and "Sleep difficulties" in tags:
            score += 3
            reasons.append("Addresses recent low sleep recovery")
        if social_val <= 2 and res.category in {"peer", "campus"}:
            score += 3
            reasons.append("Offers low-pressure social connection")
        if support_level == "High" and res.category == "professional":
            score += 4
            reasons.append("Recommended because your current support need is elevated")
        elif support_level == "Moderate" and res.category in {"self-help", "peer", "academic"}:
            score += 2
            reasons.append("Practical step for moderate day-to-day pressure")
        elif res.category == "self-help":
            score += 1

        if score > 0:
            explanation = "; ".join(reasons) if reasons else f"Helpful {res.category} option for {concern or 'well-being'}."
            scored.append((score, res, explanation))

    scored.sort(key=lambda item: item[0], reverse=True)
    top_items = scored[:4]

    results = []
    for _score, res, reason in top_items:
        rec = Recommendation(
            student_id=student_id,
            resource_id=res.id,
            source_type=source_type,
            concern_category=concern or "General well-being",
            title=res.title,
            target_category=res.category,
            reason=reason,
        )
        db.add(rec)
        results.append(
            {
                "resource_id": res.id,
                "title": res.title,
                "category": res.category,
                "reason": reason,
                "duration": res.duration,
            }
        )
    return results


def recommend_campus_activities(db: Session, student_id: str) -> list[dict]:
    """
    Smart Campus Activity Matching.
    STRICT PRIVACY BOUNDARY: Uses ONLY StudentInterest, StudentProfile
    (department/year), and past EventRegistration categories. Never accesses
    mental-health check-ins, reflections, or ML predictions.
    """
    profile = db.scalar(select(StudentProfile).where(StudentProfile.user_id == student_id))
    interest_rows = db.scalars(select(StudentInterest).where(StudentInterest.student_id == student_id)).all()

    interests = {row.interest.strip().lower() for row in interest_rows if row.interest.strip()}
    hidden_ids: set[str] = set()
    saved_ids: set[str] = set()
    for row in interest_rows:
        hidden_ids.update(json.loads(row.hidden_event_ids_json or "[]"))
        saved_ids.update(json.loads(row.saved_event_ids_json or "[]"))

    # Categories from past registrations
    past_regs = db.scalars(
        select(EventRegistration).where(
            EventRegistration.student_id == student_id,
            EventRegistration.status != "cancelled",
        )
    ).all()
    registered_event_ids = {r.event_id for r in past_regs}
    past_categories: set[str] = set()
    if registered_event_ids:
        for ev in db.scalars(select(Event).where(Event.id.in_(registered_event_ids))).all():
            past_categories.add(ev.category.lower())

    today_str = date.today().isoformat()
    events = db.scalars(
        select(Event).where(Event.status == "published", Event.event_date >= today_str)
    ).all()
    clubs_by_id = {c.id: c for c in db.scalars(select(Club).where(Club.status == "approved")).all()}

    recommendations = []
    student_dept = (profile.department if profile else "").lower()

    for ev in events:
        if ev.id in hidden_ids:
            continue
        club = clubs_by_id.get(ev.club_id)
        if club is None:
            continue

        tags = {t.lower() for t in json.loads(ev.interest_tags_json or "[]")}
        target_depts = {d.lower() for d in json.loads(ev.target_departments_json or "[]")}
        score = 0
        reasons = []

        matched_interests = [
            i for i in interests
            if i in ev.category.lower() or any(i in tag or tag in i for tag in tags) or i in ev.title.lower()
        ]
        if matched_interests:
            score += 4 * len(matched_interests)
            reasons.append(f"Matches your interests: {', '.join(sorted(matched_interests))}")

        if student_dept and (student_dept in target_depts or student_dept in club.department.lower()):
            score += 2
            reasons.append(f"Relevant to {profile.department} students")

        if ev.category.lower() in past_categories:
            score += 2
            reasons.append(f"Similar to {ev.category} events you joined")

        if not reasons:
            score += 1
            reasons.append(f"Popular upcoming {ev.category} activity on campus")

        recommendations.append(
            {
                "id": ev.id,
                "club_id": club.id,
                "club_name": club.name,
                "title": ev.title,
                "category": ev.category,
                "description": ev.description,
                "event_date": ev.event_date,
                "event_time": ev.event_time,
                "venue": ev.venue,
                "capacity": ev.capacity,
                "banner_url": ev.banner_url,
                "why_recommended": " · ".join(reasons),
                "is_registered": ev.id in registered_event_ids,
                "is_saved": ev.id in saved_ids,
                "_score": score,
            }
        )

    recommendations.sort(key=lambda item: (item["_score"], item["event_date"]), reverse=True)
    for item in recommendations:
        item.pop("_score", None)
    return recommendations[:12]
