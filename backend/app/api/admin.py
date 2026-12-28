import csv
import hashlib
import io
import json
import secrets
from datetime import date, datetime, timedelta, timezone
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import Response, StreamingResponse
from pydantic import BaseModel, Field
from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from app.auth import hash_password, require_role, require_super_admin
from app.core.config import settings
from app.database import get_db
from app.models.campus import Club, ClubMembership, Event, EventRegistration
from app.models.counselling import Appointment
from app.models.system import AdminInvitation, AnonymousSurveyResponse, NotificationPreference, PlatformSetting
from app.models.users import (
    ActivityLog,
    ClubCoordinatorProfile,
    ConsentRecord,
    CounsellorProfile,
    StudentProfile,
    User,
)
from app.models.wellbeing import (
    ModelPrediction,
    MoodCheckin,
    Recommendation,
    SupportResource,
)
from app.nlp import CONCERN_CATEGORIES
from app.services.audit import log_activity
from app.services.notifications import create_notification

router = APIRouter(tags=["Administrator Portal"])


class UserStatusRequest(BaseModel):
    status: str  # active | suspended | rejected | pending


class ApprovalRequest(BaseModel):
    approved: bool


class ResourceCreateRequest(BaseModel):
    title: str = Field(min_length=2, max_length=160)
    category: str = Field(min_length=2, max_length=64)
    concern_tags: List[str] = Field(default_factory=list)
    resource_type: str = Field(default="Guide", max_length=48)
    duration: str = Field(default="5 min", max_length=48)
    description: str = Field(min_length=5, max_length=2000)
    steps: List[str] = Field(default_factory=list)
    external_url: str = Field(default="", max_length=500)
    is_active: bool = True


class ResourceUpdateRequest(BaseModel):
    title: Optional[str] = Field(default=None, min_length=2, max_length=160)
    category: Optional[str] = Field(default=None, min_length=2, max_length=64)
    concern_tags: Optional[List[str]] = None
    resource_type: Optional[str] = Field(default=None, max_length=48)
    duration: Optional[str] = Field(default=None, max_length=48)
    description: Optional[str] = Field(default=None, min_length=5, max_length=2000)
    steps: Optional[List[str]] = None
    external_url: Optional[str] = Field(default=None, max_length=500)
    is_active: Optional[bool] = None


class AdminCreateUserRequest(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    email: str = Field(min_length=3, max_length=254)
    password: str = Field(min_length=8, max_length=128)
    role: str = Field(default="student")  # student | counsellor | coordinator
    department: str = Field(default="General Studies", max_length=120)
    usn: Optional[str] = None
    designation: Optional[str] = "Student Counsellor"
    club_name: Optional[str] = None
    club_category: Optional[str] = "Wellness and peer support"


class UserRoleUpdateRequest(BaseModel):
    role: str  # student | counsellor | coordinator | admin | super_admin


class AdminInviteCreateRequest(BaseModel):
    email: str = Field(min_length=3, max_length=254)
    role: str = Field(default="admin")  # admin | super_admin
    expires_hours: int = Field(default=48, ge=1, le=168)


class AdminAppointmentUpdateRequest(BaseModel):
    status: Optional[str] = None  # REQUESTED | CONFIRMED | RESCHEDULE_REQUESTED | COMPLETED | CANCELLED
    counsellor_id: Optional[str] = None
    response_message: Optional[str] = Field(default=None, max_length=1000)


class SettingsUpdateRequest(BaseModel):
    settings: dict[str, str]


class EventModerationRequest(BaseModel):
    status: str  # published | hidden | cancelled


def _iso_week_for_date(d: date) -> str:
    yr, wk, _ = d.isocalendar()
    return f"{yr}-W{wk:02d}"


def _checkin_matches_concern(c: MoodCheckin, concern: str) -> bool:
    if concern == "Academic pressure":
        return c.academic_pressure >= 3.5
    if concern == "Stress":
        return c.stress_level >= 3.5
    if concern == "Sleep difficulties":
        return c.sleep_quality <= 2.5
    if concern == "Loneliness":
        return c.social_connection <= 2.5
    if concern == "Emotional difficulties":
        return c.mood_score <= 2.5 or c.overall_wellbeing <= 2.5
    if concern == "General well-being":
        return c.well_being_score >= 3.5
    return True


def _build_institutional_insights(
    db: Session,
    time_filter: str = "all",
    concern_filter: str = "all",
) -> dict:
    min_k = settings.min_group_size
    setting_row = db.get(PlatformSetting, "min_analytics_group_size")
    if setting_row:
        try:
            min_k = max(3, int(setting_row.value))
        except ValueError:
            pass

    students = db.scalars(select(User).where(User.role == "student")).all()
    counsellors = db.scalars(select(User).where(User.role == "counsellor")).all()
    coordinators = db.scalars(select(User).where(User.role == "coordinator")).all()
    clubs = db.scalars(select(Club)).all()
    events = db.scalars(select(Event)).all()
    all_checkins = db.scalars(select(MoodCheckin).order_by(MoodCheckin.checkin_date)).all()
    appointments = db.scalars(select(Appointment)).all()
    event_regs = db.scalars(select(EventRegistration).where(EventRegistration.status.in_(["registered", "attended"]))).all()
    club_members = db.scalars(select(ClubMembership).where(ClubMembership.status == "approved")).all()
    recs = db.scalars(select(Recommendation)).all()
    all_nlp_preds = db.scalars(select(ModelPrediction).where(ModelPrediction.prediction_source == "nlp_tfidf")).all()

    available_weeks = sorted({_iso_week_for_date(date.fromisoformat(c.checkin_date)) for c in all_checkins})
    last_4_weeks = set(available_weeks[-4:]) if available_weeks else set()
    recent_cutoff = (date.today() - timedelta(days=28)).isoformat()

    def _in_time(iso_date_str: str) -> bool:
        if not time_filter or time_filter == "all":
            return True
        if time_filter == "last_4_weeks":
            if last_4_weeks:
                return _iso_week_for_date(date.fromisoformat(iso_date_str)) in last_4_weeks
            return iso_date_str >= recent_cutoff
        return _iso_week_for_date(date.fromisoformat(iso_date_str)) == time_filter

    # Filter NLP predictions by time and concern
    nlp_time_filtered = [p for p in all_nlp_preds if _in_time(p.created_at.date().isoformat())]
    concern_students: set[str] = set()
    if concern_filter and concern_filter != "all":
        for p in nlp_time_filtered:
            if p.predicted_label == concern_filter and p.student_id:
                concern_students.add(p.student_id)
        nlp_preds = [p for p in nlp_time_filtered if p.predicted_label == concern_filter]
    else:
        nlp_preds = nlp_time_filtered

    # Filter check-ins by time and concern
    checkins = [
        c for c in all_checkins
        if _in_time(c.checkin_date)
        and (
            not concern_filter
            or concern_filter == "all"
            or c.student_id in concern_students
            or _checkin_matches_concern(c, concern_filter)
        )
    ]

    # Filter recommendations by time & concern
    filtered_recs = [
        r for r in recs
        if _in_time(r.created_at.date().isoformat())
        and (not concern_filter or concern_filter == "all" or r.concern_category == concern_filter)
    ]

    # Weekly wellbeing & academic pressure trends
    weekly_buckets: dict[str, list[MoodCheckin]] = {}
    for c in checkins:
        wk = _iso_week_for_date(date.fromisoformat(c.checkin_date))
        weekly_buckets.setdefault(wk, []).append(c)

    weekly_wellbeing = []
    for wk, items in sorted(weekly_buckets.items()):
        weekly_wellbeing.append(
            {
                "week": wk,
                "score": round(sum(i.well_being_score for i in items) / len(items), 2),
                "academic_pressure": round(sum(i.academic_pressure for i in items) / len(items), 2),
                "stress": round(sum(i.stress_level for i in items) / len(items), 2),
                "count": len(items),
                "unique_students": len({i.student_id for i in items}),
            }
        )

    # Concern distribution from NLP predictions (privacy-safe aggregates)
    concern_counts: dict[str, int] = {}
    for p in nlp_preds:
        concern_counts[p.predicted_label] = concern_counts.get(p.predicted_label, 0) + 1
    total_concerns = sum(concern_counts.values())
    concern_distribution = []
    if total_concerns > 0:
        for label, cnt in sorted(concern_counts.items(), key=lambda kv: kv[1], reverse=True):
            concern_distribution.append(
                {
                    "concern": label,
                    "count": cnt if cnt >= min_k or total_concerns >= min_k else None,
                    "percentage": round((cnt / total_concerns) * 100),
                }
            )

    active_students_with_checkins = len({c.student_id for c in checkins})
    accepted_or_completed_recs = sum(1 for r in filtered_recs if r.accepted or r.completed or r.saved)
    support_nav_rate = round((accepted_or_completed_recs / len(filtered_recs)) * 100) if filtered_recs else 0
    common_concern = concern_distribution[0]["concern"] if concern_distribution else (
        concern_filter if concern_filter != "all" else "Not enough data yet"
    )

    avg_wellbeing = round(sum(c.well_being_score for c in checkins) / len(checkins), 2) if checkins else None
    avg_academic_pressure = round(sum(c.academic_pressure for c in checkins) / len(checkins), 2) if checkins else None

    # Department check-in participation with strict small-group suppression (k >= min_k)
    dept_counts: dict[str, int] = {}
    for s in students:
        if s.student_profile:
            dept = s.student_profile.department
            dept_counts[dept] = dept_counts.get(dept, 0) + 1
    department_breakdown = [
        {"department": dept, "students": cnt if cnt >= min_k else f"<{min_k} (suppressed)"}
        for dept, cnt in sorted(dept_counts.items())
    ]

    # Anonymous pulse survey aggregates
    survey_rows = [
        r for r in db.scalars(select(AnonymousSurveyResponse)).all()
        if _in_time(r.submitted_date)
    ]
    survey_count = len(survey_rows)
    if survey_count >= min_k:
        survey_summary = {
            "suppressed": False,
            "response_count": survey_count,
            "min_group_size": min_k,
            "avg_academic_pressure": round(sum(r.academic_pressure_rating for r in survey_rows) / survey_count, 2),
            "avg_campus_environment": round(sum(r.campus_environment_rating for r in survey_rows) / survey_count, 2),
            "avg_support_availability": round(sum(r.support_availability_rating for r in survey_rows) / survey_count, 2),
            "pct_high_academic_pressure": round(sum(1 for r in survey_rows if r.academic_pressure_rating >= 4) / survey_count * 100, 1),
            "pct_needing_academic_mentoring": round(sum(1 for r in survey_rows if r.needs_academic_mentoring) / survey_count * 100, 1),
            "pct_interested_peer_support": round(sum(1 for r in survey_rows if r.interested_in_peer_support) / survey_count * 100, 1),
            "pct_campus_activity_participation": round(sum(1 for r in survey_rows if r.participates_in_campus_activities) / survey_count * 100, 1),
        }
    else:
        survey_summary = {
            "suppressed": True,
            "response_count": survey_count,
            "min_group_size": min_k,
            "message": f"At least {min_k} anonymous responses are required before aggregate survey statistics are displayed.",
        }

    # Sample-size indicators & Low-sample warning
    low_sample_warning = len(checkins) < min_k or active_students_with_checkins < min_k
    low_sample_message = (
        f"Low sample size ({len(checkins)} check-ins from {active_students_with_checkins} unique students; threshold is {min_k}). Avoid drawing broad conclusions until more data is collected."
        if low_sample_warning
        else ""
    )

    # Dynamic Recommended Staff Actions based on real filtered metrics
    pending_appts = sum(1 for a in appointments if a.status in {"REQUESTED", "RESCHEDULE_REQUESTED"})
    active_counsellors = sum(1 for c in counsellors if c.status == "active")
    pending_counsellors = sum(1 for c in counsellors if c.status == "pending")
    pending_coords = sum(1 for c in coordinators if c.status == "pending")
    pending_clubs = sum(1 for c in clubs if c.status == "pending")

    recommended_actions = []
    if low_sample_warning:
        recommended_actions.append(
            {
                "id": "low_sample",
                "severity": "info",
                "title": "Low sample size — interpret cautiously",
                "description": f"Current selection has {len(checkins)} check-ins across {active_students_with_checkins} unique students. Avoid institutional policy changes until sample size reaches at least {min_k}.",
                "action_label": "View Anonymous Pulse",
                "action_tab": "overview",
            }
        )
    if filtered_recs and support_nav_rate < 45:
        recommended_actions.append(
            {
                "id": "low_support_nav",
                "severity": "warning",
                "title": "Review support resource accessibility",
                "description": f"Support navigation engagement is {support_nav_rate}% in the selected slice. Consider featuring practical self-help and mentoring guides more prominently.",
                "action_label": "Manage Resources",
                "action_tab": "resources",
            }
        )
    if (avg_academic_pressure is not None and avg_academic_pressure >= 3.6) or common_concern in {"Academic pressure", "Examination Stress"}:
        recommended_actions.append(
            {
                "id": "high_academic_stress",
                "severity": "warning",
                "title": "Consider an academic stress management workshop",
                "description": (
                    f"Average academic pressure is {avg_academic_pressure}/5"
                    if avg_academic_pressure is not None
                    else f"{common_concern} is the leading reflection theme"
                ) + ". Coordinating study-planning and exam-prep workshops may help.",
                "action_label": "Review Academic Resources",
                "action_tab": "resources",
            }
        )
    if pending_appts >= 3 or (pending_appts > 0 and active_counsellors > 0 and pending_appts >= active_counsellors * 2):
        recommended_actions.append(
            {
                "id": "high_pending_appts",
                "severity": "warning",
                "title": "Review counsellor availability & appointment queue",
                "description": f"{pending_appts} appointment requests are currently awaiting scheduling across {active_counsellors} active counsellors.",
                "action_label": "Open Appointment Queue",
                "action_tab": "appointments",
            }
        )
    if pending_counsellors > 0 or pending_coords > 0 or pending_clubs > 0:
        recommended_actions.append(
            {
                "id": "pending_approvals",
                "severity": "action",
                "title": "Review pending account & club approvals",
                "description": f"{pending_counsellors} counsellor(s), {pending_coords} coordinator(s), and {pending_clubs} club(s) are awaiting verification.",
                "action_label": "Review Approvals",
                "action_tab": "users",
            }
        )
    if not survey_summary.get("suppressed") and survey_summary.get("pct_needing_academic_mentoring", 0) >= 50:
        recommended_actions.append(
            {
                "id": "pulse_mentoring",
                "severity": "info",
                "title": "Expand academic mentoring capacity",
                "description": f"{survey_summary['pct_needing_academic_mentoring']}% of anonymous pulse respondents expressed interest in academic mentoring.",
                "action_label": "Manage Resources",
                "action_tab": "resources",
            }
        )
    if not recommended_actions:
        recommended_actions.append(
            {
                "id": "steady_state",
                "severity": "ok",
                "title": "Campus support operations are steady",
                "description": "No urgent bottlenecks detected in the current filter window. Continue monitoring weekly aggregate trends.",
                "action_label": "Download Report",
                "action_tab": "overview",
            }
        )

    return {
        "min_group_size": min_k,
        "applied_filters": {"time_filter": time_filter, "concern_filter": concern_filter},
        "available_weeks": available_weeks,
        "available_concerns": ["all"] + [c for c in CONCERN_CATEGORIES],
        "sample_size": {
            "checkins": len(checkins),
            "unique_students": active_students_with_checkins,
            "reflections_analyzed": total_concerns,
            "total_registered_students": len(students),
        },
        "low_sample_warning": low_sample_warning,
        "low_sample_message": low_sample_message,
        "total_students": len(students),
        "active_users": active_students_with_checkins,
        "total_checkins": len(checkins),
        "avg_wellbeing": avg_wellbeing,
        "avg_academic_pressure": avg_academic_pressure,
        "total_counsellors": len(counsellors),
        "active_counsellors": active_counsellors,
        "approved_clubs": sum(1 for c in clubs if c.status == "approved"),
        "published_events": sum(1 for e in events if e.status == "published"),
        "event_registrations": len(event_regs),
        "club_memberships": len(club_members),
        "appointments_total": len(appointments),
        "appointments_completed": sum(1 for a in appointments if a.status == "COMPLETED"),
        "appointments_pending": pending_appts,
        "support_navigation_rate": support_nav_rate,
        "common_concern": common_concern,
        "weekly_wellbeing": weekly_wellbeing,
        "concern_distribution": concern_distribution,
        "department_breakdown": department_breakdown,
        "anonymous_survey_summary": survey_summary,
        "recommended_actions": recommended_actions,
        "disclaimer": (
            "Aggregated & anonymized insights with small-group privacy suppression. "
            "Private reflections and counsellor clinical notes are never exposed here."
        ),
    }


@router.get("/api/trends")
def get_trends(
    time_filter: str = "all",
    concern_filter: str = "all",
    user: dict = Depends(require_role("admin")),
    db: Session = Depends(get_db),
):
    return _build_institutional_insights(db, time_filter=time_filter, concern_filter=concern_filter)


@router.get("/api/admin/insights")
def get_admin_insights(
    time_filter: str = "all",
    concern_filter: str = "all",
    user: dict = Depends(require_role("admin")),
    db: Session = Depends(get_db),
):
    return _build_institutional_insights(db, time_filter=time_filter, concern_filter=concern_filter)


@router.get("/api/admin/surveys/insights")
def get_survey_insights(user: dict = Depends(require_role("admin")), db: Session = Depends(get_db)):
    return _build_institutional_insights(db)["anonymous_survey_summary"]


@router.get("/api/admin/dashboard")
def admin_dashboard(
    time_filter: str = "all",
    concern_filter: str = "all",
    user: dict = Depends(require_role("admin")),
    db: Session = Depends(get_db),
):
    insights = _build_institutional_insights(db, time_filter=time_filter, concern_filter=concern_filter)
    pending_counsellors = db.scalars(
        select(User).where(User.role == "counsellor", User.status == "pending")
    ).all()
    pending_coordinators = db.scalars(
        select(User).where(User.role == "coordinator", User.status == "pending")
    ).all()
    pending_clubs = db.scalars(select(Club).where(Club.status == "pending")).all()
    return {
        "insights": insights,
        "pending_counsellor_approvals": len(pending_counsellors),
        "pending_coordinator_approvals": len(pending_coordinators),
        "pending_club_approvals": len(pending_clubs),
    }


@router.get("/api/admin/students")
def admin_list_students(
    limit: int = 100,
    offset: int = 0,
    user: dict = Depends(require_role("admin")),
    db: Session = Depends(get_db),
):
    all_students = db.scalars(select(User).where(User.role == "student").order_by(desc(User.created_at))).all()
    safe_limit = max(1, min(limit, 250))
    safe_offset = max(0, offset)
    students = all_students[safe_offset:safe_offset + safe_limit]
    return {
        "total": len(all_students),
        "students": [
            {
                "id": s.id,
                "name": s.name,
                "email": s.email,
                "status": s.status,
                "usn": s.student_profile.usn if s.student_profile else "",
                "department": s.student_profile.department if s.student_profile else "",
                "year_of_study": s.student_profile.year_of_study if s.student_profile else 1,
                "semester": s.student_profile.semester if s.student_profile else 1,
                "section": s.student_profile.section if s.student_profile else "A",
                "created_at": s.created_at.isoformat(),
            }
            for s in students
        ]
    }


@router.patch("/api/admin/users/{user_id}/status")
def admin_set_user_status(
    user_id: str,
    data: UserStatusRequest,
    user: dict = Depends(require_role("admin")),
    db: Session = Depends(get_db),
):
    target = db.get(User, user_id)
    if target is None:
        raise HTTPException(status_code=404, detail="User not found.")
    if data.status not in {"active", "suspended", "rejected", "pending"}:
        raise HTTPException(status_code=422, detail="Invalid status.")
    target.status = data.status
    log_activity(
        db,
        user_id=user["sub"],
        actor_role="admin",
        action="user_status_changed",
        target_type="user",
        target_id=target.id,
        details={"status": data.status},
    )
    db.commit()
    return {"id": target.id, "status": target.status}


@router.get("/api/admin/counsellors")
def admin_list_counsellors(user: dict = Depends(require_role("admin")), db: Session = Depends(get_db)):
    counsellors = db.scalars(select(User).where(User.role == "counsellor").order_by(desc(User.created_at))).all()
    return {
        "counsellors": [
            {
                "id": c.id,
                "name": c.name,
                "email": c.email,
                "status": c.status,
                "designation": c.counsellor_profile.designation if c.counsellor_profile else "",
                "department": c.counsellor_profile.department if c.counsellor_profile else "",
                "areas_of_support": json.loads(c.counsellor_profile.areas_of_support_json or "[]") if c.counsellor_profile else [],
                "availability_summary": c.counsellor_profile.availability_summary if c.counsellor_profile else "",
                "is_approved": c.counsellor_profile.is_approved if c.counsellor_profile else False,
                "created_at": c.created_at.isoformat(),
            }
            for c in counsellors
        ]
    }


@router.patch("/api/admin/counsellors/{counsellor_id}/approve")
def admin_approve_counsellor(
    counsellor_id: str,
    data: ApprovalRequest,
    user: dict = Depends(require_role("admin")),
    db: Session = Depends(get_db),
):
    c = db.get(User, counsellor_id)
    if c is None or c.role != "counsellor":
        raise HTTPException(status_code=404, detail="Counsellor not found.")
    c.status = "active" if data.approved else "rejected"
    if c.counsellor_profile:
        c.counsellor_profile.is_approved = data.approved
    create_notification(
        db,
        user_id=c.id,
        category="account",
        title="Counsellor account review",
        message="Your MindBridge counsellor account has been approved." if data.approved else "Your counsellor application was not approved.",
        link="/counsellor",
    )
    log_activity(db, user_id=user["sub"], actor_role="admin", action="counsellor_approval", target_type="user", target_id=c.id, details={"approved": data.approved})
    db.commit()
    return {"id": c.id, "status": c.status, "approved": data.approved}


@router.get("/api/admin/coordinators")
def admin_list_coordinators(user: dict = Depends(require_role("admin")), db: Session = Depends(get_db)):
    coords = db.scalars(select(User).where(User.role == "coordinator").order_by(desc(User.created_at))).all()
    clubs = {c.coordinator_id: c for c in db.scalars(select(Club)).all() if c.coordinator_id}
    return {
        "coordinators": [
            {
                "id": u.id,
                "name": u.name,
                "email": u.email,
                "status": u.status,
                "club_name": u.coordinator_profile.club_name if u.coordinator_profile else (clubs[u.id].name if u.id in clubs else ""),
                "club_category": u.coordinator_profile.club_category if u.coordinator_profile else "",
                "department": u.coordinator_profile.department if u.coordinator_profile else "",
                "is_approved": u.coordinator_profile.is_approved if u.coordinator_profile else False,
            }
            for u in coords
        ]
    }


@router.patch("/api/admin/coordinators/{coordinator_id}/approve")
def admin_approve_coordinator(
    coordinator_id: str,
    data: ApprovalRequest,
    user: dict = Depends(require_role("admin")),
    db: Session = Depends(get_db),
):
    coord = db.get(User, coordinator_id)
    if coord is None or coord.role != "coordinator":
        raise HTTPException(status_code=404, detail="Coordinator not found.")
    coord.status = "active" if data.approved else "rejected"
    if coord.coordinator_profile:
        coord.coordinator_profile.is_approved = data.approved
    club = db.scalar(select(Club).where(Club.coordinator_id == coord.id))
    if club:
        club.status = "approved" if data.approved else "rejected"
    create_notification(
        db,
        user_id=coord.id,
        category="account",
        title="Coordinator account review",
        message="Your MindBridge coordinator account has been approved." if data.approved else "Your coordinator application was not approved.",
        link="/coordinator",
    )
    log_activity(db, user_id=user["sub"], actor_role=user["role"], action="coordinator_approval", target_type="user", target_id=coord.id, details={"approved": data.approved})
    db.commit()
    return {"id": coord.id, "status": coord.status, "approved": data.approved}


@router.post("/api/admin/users", status_code=201)
def admin_create_user(
    data: AdminCreateUserRequest,
    user: dict = Depends(require_role("admin")),
    db: Session = Depends(get_db),
):
    email = data.email.strip().lower()
    if db.scalar(select(User).where(User.email == email)):
        raise HTTPException(status_code=409, detail="An account with this email already exists.")
    if data.role not in {"student", "counsellor", "coordinator"}:
        raise HTTPException(status_code=422, detail="Admin can provision student, counsellor, or coordinator accounts here. Use Super Admin invitations for new admins.")

    new_user = User(
        name=data.name.strip(),
        email=email,
        password_hash=hash_password(data.password),
        role=data.role,
        status="active",
    )
    db.add(new_user)
    db.flush()
    db.add(NotificationPreference(user_id=new_user.id))

    if data.role == "student":
        usn = (data.usn or f"MB-{secrets.token_hex(4).upper()}").strip().upper()
        if db.scalar(select(StudentProfile).where(StudentProfile.usn == usn)):
            raise HTTPException(status_code=409, detail="An account with this USN already exists.")
        db.add(StudentProfile(user_id=new_user.id, usn=usn, department=data.department.strip()))
        for scope, granted in [
            ("share_checkins_with_counsellor", False),
            ("share_reflections_with_counsellor", False),
            ("followup_reminders", True),
            ("anonymous_research", True),
        ]:
            db.add(ConsentRecord(student_id=new_user.id, scope=scope, granted=granted))
    elif data.role == "counsellor":
        db.add(
            CounsellorProfile(
                user_id=new_user.id,
                designation=(data.designation or "Student Counsellor").strip(),
                department=data.department.strip(),
                is_approved=True,
            )
        )
    elif data.role == "coordinator":
        club_name = (data.club_name or f"{data.name.strip()} Campus Club").strip()
        if db.scalar(select(Club).where(Club.name == club_name)):
            raise HTTPException(status_code=409, detail="A club with this name already exists.")
        db.add(
            ClubCoordinatorProfile(
                user_id=new_user.id,
                club_name=club_name,
                club_category=(data.club_category or "Wellness and peer support").strip(),
                department=data.department.strip(),
                is_approved=True,
            )
        )
        db.add(
            Club(
                coordinator_id=new_user.id,
                name=club_name,
                category=(data.club_category or "Wellness and peer support").strip(),
                department=data.department.strip(),
                description=f"{club_name} student community.",
                contact_email=email,
                status="approved",
            )
        )

    log_activity(db, user_id=user["sub"], actor_role=user["role"], action="admin_created_user", target_type="user", target_id=new_user.id, details={"role": data.role})
    db.commit()
    return {"id": new_user.id, "name": new_user.name, "email": new_user.email, "role": new_user.role, "status": new_user.status}


@router.patch("/api/admin/users/{user_id}/role")
def super_admin_assign_role(
    user_id: str,
    data: UserRoleUpdateRequest,
    user: dict = Depends(require_super_admin),
    db: Session = Depends(get_db),
):
    target = db.get(User, user_id)
    if target is None:
        raise HTTPException(status_code=404, detail="User not found.")
    if data.role not in {"student", "counsellor", "coordinator", "admin", "super_admin"}:
        raise HTTPException(status_code=422, detail="Invalid role.")
    target.role = data.role
    log_activity(db, user_id=user["sub"], actor_role=user["role"], action="user_role_assigned", target_type="user", target_id=target.id, details={"role": data.role})
    db.commit()
    return {"id": target.id, "role": target.role}


@router.get("/api/admin/invitations")
def list_admin_invitations(
    user: dict = Depends(require_super_admin),
    db: Session = Depends(get_db),
):
    invites = db.scalars(select(AdminInvitation).order_by(desc(AdminInvitation.created_at))).all()
    admins = db.scalars(select(User).where(User.role.in_(["admin", "super_admin"]))).all()
    return {
        "invitations": [
            {
                "id": inv.id,
                "email": inv.email,
                "role": inv.role,
                "expires_at": inv.expires_at.isoformat(),
                "accepted_at": inv.accepted_at.isoformat() if inv.accepted_at else None,
                "created_at": inv.created_at.isoformat(),
            }
            for inv in invites
        ],
        "admin_users": [
            {
                "id": a.id,
                "name": a.name,
                "email": a.email,
                "role": a.role,
                "status": a.status,
                "created_at": a.created_at.isoformat(),
            }
            for a in admins
        ],
    }


@router.post("/api/admin/invitations", status_code=201)
def create_admin_invitation(
    data: AdminInviteCreateRequest,
    user: dict = Depends(require_super_admin),
    db: Session = Depends(get_db),
):
    email = data.email.strip().lower()
    if db.scalar(select(User).where(User.email == email)):
        raise HTTPException(status_code=409, detail="An account with this email already exists.")
    if data.role not in {"admin", "super_admin"}:
        raise HTTPException(status_code=422, detail="Invitation role must be admin or super_admin.")

    raw_token = secrets.token_urlsafe(24)
    token_hash = hashlib.sha256(raw_token.encode()).hexdigest()
    inv = AdminInvitation(
        email=email,
        role=data.role,
        token_hash=token_hash,
        invited_by=str(user["sub"]),
        expires_at=datetime.now(timezone.utc) + timedelta(hours=data.expires_hours),
    )
    db.add(inv)
    log_activity(db, user_id=user["sub"], actor_role=user["role"], action="admin_invited", target_type="admin_invitation", target_id=email, details={"role": data.role})
    db.commit()
    return {
        "id": inv.id,
        "email": inv.email,
        "role": inv.role,
        "invite_token": raw_token,
        "expires_at": inv.expires_at.isoformat(),
    }


@router.patch("/api/admin/appointments/{appointment_id}")
def admin_update_appointment(
    appointment_id: str,
    data: AdminAppointmentUpdateRequest,
    user: dict = Depends(require_role("admin")),
    db: Session = Depends(get_db),
):
    appt = db.get(Appointment, appointment_id)
    if appt is None:
        raise HTTPException(status_code=404, detail="Appointment not found.")

    if data.counsellor_id:
        c = db.get(User, data.counsellor_id)
        if c is None or c.role != "counsellor" or c.status != "active":
            raise HTTPException(status_code=404, detail="Active counsellor not found.")
        appt.counsellor_user_id = c.id
        appt.counselor_name = c.name
        create_notification(
            db,
            user_id=c.id,
            category="appointment",
            title="Appointment assigned to you",
            message=f"An administrator assigned a session on {appt.preferred_date} ({appt.preferred_time}) to you.",
            link="/counsellor",
        )

    if data.status:
        if data.status not in {"REQUESTED", "CONFIRMED", "RESCHEDULE_REQUESTED", "COMPLETED", "CANCELLED"}:
            raise HTTPException(status_code=422, detail="Invalid appointment status.")
        appt.status = data.status
        create_notification(
            db,
            user_id=appt.student_id,
            category="appointment",
            title="Appointment status updated",
            message=f"Your appointment on {appt.preferred_date} ({appt.preferred_time}) is now {appt.status}.",
            link="/appointments",
        )

    if data.response_message is not None:
        appt.counsellor_response = data.response_message.strip()

    log_activity(db, user_id=user["sub"], actor_role=user["role"], action="admin_updated_appointment", target_type="appointment", target_id=appt.id, details={"status": appt.status})
    db.commit()
    return {"id": appt.id, "status": appt.status, "counsellor_id": appt.counsellor_user_id, "counselor": appt.counselor_name}


@router.get("/api/admin/clubs")
def admin_list_clubs(user: dict = Depends(require_role("admin")), db: Session = Depends(get_db)):
    clubs = db.scalars(select(Club).order_by(desc(Club.created_at))).all()
    users = {u.id: u for u in db.scalars(select(User)).all()}
    return {
        "clubs": [
            {
                "id": c.id,
                "name": c.name,
                "category": c.category,
                "department": c.department,
                "description": c.description,
                "coordinator_id": c.coordinator_id,
                "coordinator_name": users[c.coordinator_id].name if c.coordinator_id in users else "Unassigned",
                "status": c.status,
                "created_at": c.created_at.isoformat(),
            }
            for c in clubs
        ]
    }


@router.patch("/api/admin/clubs/{club_id}/approve")
def admin_approve_club(
    club_id: str,
    data: ApprovalRequest,
    user: dict = Depends(require_role("admin")),
    db: Session = Depends(get_db),
):
    club = db.get(Club, club_id)
    if club is None:
        raise HTTPException(status_code=404, detail="Club not found.")
    club.status = "approved" if data.approved else "rejected"
    if club.coordinator_id:
        coord = db.get(User, club.coordinator_id)
        if coord:
            coord.status = "active" if data.approved else "rejected"
            if coord.coordinator_profile:
                coord.coordinator_profile.is_approved = data.approved
            create_notification(
                db,
                user_id=coord.id,
                category="club",
                title="Club approval update",
                message=f"{club.name} has been {'approved' if data.approved else 'rejected'} by administration.",
                link="/coordinator",
            )
    log_activity(db, user_id=user["sub"], actor_role="admin", action="club_approval", target_type="club", target_id=club.id, details={"approved": data.approved})
    db.commit()
    return {"id": club.id, "status": club.status}


@router.get("/api/admin/events")
def admin_list_events(user: dict = Depends(require_role("admin")), db: Session = Depends(get_db)):
    events = db.scalars(select(Event).order_by(desc(Event.event_date))).all()
    clubs = {c.id: c.name for c in db.scalars(select(Club)).all()}
    return {
        "events": [
            {
                "id": e.id,
                "club_name": clubs.get(e.club_id, "Club"),
                "title": e.title,
                "category": e.category,
                "event_date": e.event_date,
                "venue": e.venue,
                "capacity": e.capacity,
                "status": e.status,
            }
            for e in events
        ]
    }


@router.patch("/api/admin/events/{event_id}/moderate")
def admin_moderate_event(
    event_id: str,
    data: EventModerationRequest,
    user: dict = Depends(require_role("admin")),
    db: Session = Depends(get_db),
):
    ev = db.get(Event, event_id)
    if ev is None:
        raise HTTPException(status_code=404, detail="Event not found.")
    if data.status not in {"published", "hidden", "cancelled"}:
        raise HTTPException(status_code=422, detail="Invalid event status.")
    ev.status = data.status
    db.commit()
    return {"id": ev.id, "status": ev.status}


@router.get("/api/admin/resources")
def admin_list_resources(user: dict = Depends(require_role("admin")), db: Session = Depends(get_db)):
    rows = db.scalars(select(SupportResource).order_by(SupportResource.category, SupportResource.title)).all()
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
                "is_active": r.is_active,
            }
            for r in rows
        ]
    }


@router.post("/api/admin/resources", status_code=201)
def admin_create_resource(
    data: ResourceCreateRequest,
    user: dict = Depends(require_role("admin")),
    db: Session = Depends(get_db),
):
    res = SupportResource(
        title=data.title.strip(),
        category=data.category.strip(),
        concern_tags_json=json.dumps(data.concern_tags),
        resource_type=data.resource_type.strip(),
        duration=data.duration.strip(),
        description=data.description.strip(),
        steps_json=json.dumps(data.steps),
        external_url=data.external_url.strip(),
        is_active=data.is_active,
    )
    db.add(res)
    db.commit()
    db.refresh(res)
    return {"id": res.id, "title": res.title}


@router.put("/api/admin/resources/{resource_id}")
@router.patch("/api/admin/resources/{resource_id}")
def admin_update_resource(
    resource_id: str,
    data: ResourceUpdateRequest,
    user: dict = Depends(require_role("admin")),
    db: Session = Depends(get_db),
):
    res = db.get(SupportResource, resource_id)
    if res is None:
        raise HTTPException(status_code=404, detail="Resource not found.")
    if data.title is not None:
        res.title = data.title.strip()
    if data.category is not None:
        res.category = data.category.strip()
    if data.concern_tags is not None:
        res.concern_tags_json = json.dumps(data.concern_tags)
    if data.resource_type is not None:
        res.resource_type = data.resource_type.strip()
    if data.duration is not None:
        res.duration = data.duration.strip()
    if data.description is not None:
        res.description = data.description.strip()
    if data.steps is not None:
        res.steps_json = json.dumps(data.steps)
    if data.external_url is not None:
        res.external_url = data.external_url.strip()
    if data.is_active is not None:
        res.is_active = data.is_active
    db.commit()
    return {"id": res.id, "title": res.title, "category": res.category, "is_active": res.is_active}


@router.delete("/api/admin/resources/{resource_id}")
def admin_delete_resource(
    resource_id: str,
    user: dict = Depends(require_role("admin")),
    db: Session = Depends(get_db),
):
    res = db.get(SupportResource, resource_id)
    if res is None:
        raise HTTPException(status_code=404, detail="Resource not found.")
    db.delete(res)
    db.commit()
    return {"deleted": True}


@router.get("/api/admin/settings")
def admin_get_settings(user: dict = Depends(require_role("admin")), db: Session = Depends(get_db)):
    rows = db.scalars(select(PlatformSetting)).all()
    return {
        "settings": [
            {"key": r.key, "value": r.value, "description": r.description}
            for r in rows
        ]
    }


@router.put("/api/admin/settings")
def admin_update_settings(
    data: SettingsUpdateRequest,
    user: dict = Depends(require_role("admin")),
    db: Session = Depends(get_db),
):
    for key, val in data.settings.items():
        row = db.get(PlatformSetting, key)
        if row:
            row.value = str(val)
        else:
            db.add(PlatformSetting(key=key, value=str(val)))
    log_activity(db, user_id=user["sub"], actor_role="admin", action="settings_updated", target_type="settings", details=data.settings)
    db.commit()
    return {"updated": len(data.settings)}


@router.get("/api/admin/audit-logs")
def admin_audit_logs(user: dict = Depends(require_role("admin")), db: Session = Depends(get_db)):
    rows = db.scalars(select(ActivityLog).order_by(desc(ActivityLog.created_at)).limit(50)).all()
    return {
        "logs": [
            {
                "id": l.id,
                "actor_role": l.actor_role,
                "action": l.action,
                "target_type": l.target_type,
                "target_id": l.target_id,
                "created_at": l.created_at.isoformat(),
            }
            for l in rows
        ]
    }


# ---------------------------------------------------------------------------
# Reports (CSV & Valid PDF)
# ---------------------------------------------------------------------------

@router.get("/api/admin/reports/csv")
def download_csv_report(
    time_filter: str = "all",
    concern_filter: str = "all",
    user: dict = Depends(require_role("admin")),
    db: Session = Depends(get_db),
):
    insights = _build_institutional_insights(db, time_filter=time_filter, concern_filter=concern_filter)
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(["MindBridge Institutional Summary Report", date.today().isoformat()])
    writer.writerow(["Filters", f"time={time_filter}", f"concern={concern_filter}"])
    writer.writerow(["Metric", "Value"])
    for key in [
        "total_students",
        "active_users",
        "total_checkins",
        "avg_wellbeing",
        "avg_academic_pressure",
        "total_counsellors",
        "approved_clubs",
        "published_events",
        "event_registrations",
        "club_memberships",
        "appointments_total",
        "appointments_completed",
        "appointments_pending",
        "support_navigation_rate",
        "common_concern",
    ]:
        writer.writerow([key, insights[key]])
    writer.writerow([])
    writer.writerow(["Concern Category", "Percentage"])
    for item in insights["concern_distribution"]:
        writer.writerow([item["concern"], f"{item['percentage']}%"])
    buf.seek(0)
    return StreamingResponse(
        iter([buf.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": "attachment; filename=mindbridge_institutional_report.csv"},
    )


def _build_minimal_pdf(lines: list[str]) -> bytes:
    """Generates a valid single-page PDF 1.4 document with zero external deps."""
    def esc(text: str) -> str:
        return text.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")

    content_ops = ["BT", "/F1 12 Tf", "50 760 Td", "16 TL"]
    for idx, line in enumerate(lines[:42]):
        if idx == 0:
            content_ops.append(f"/F1 15 Tf ({esc(line)}) Tj T* /F1 11 Tf")
        else:
            content_ops.append(f"({esc(line)}) Tj T*")
    content_ops.append("ET")
    stream_bytes = "\n".join(content_ops).encode("latin-1", errors="replace")

    objects = [
        b"1 0 obj\n<< /Type /Catalog /Pages 2 0 R >>\nendobj\n",
        b"2 0 obj\n<< /Type /Pages /Kids [3 0 R] /Count 1 >>\nendobj\n",
        b"3 0 obj\n<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents 4 0 R /Resources << /Font << /F1 5 0 R >> >> >>\nendobj\n",
        f"4 0 obj\n<< /Length {len(stream_bytes)} >>\nstream\n".encode("ascii") + stream_bytes + b"\nendstream\nendobj\n",
        b"5 0 obj\n<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>\nendobj\n",
    ]
    out = bytearray(b"%PDF-1.4\n")
    offsets = []
    for obj in objects:
        offsets.append(len(out))
        out.extend(obj)
    xref_pos = len(out)
    out.extend(f"xref\n0 {len(objects) + 1}\n0000000000 65535 f \n".encode("ascii"))
    for off in offsets:
        out.extend(f"{off:010d} 00000 n \n".encode("ascii"))
    out.extend(
        f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\nstartxref\n{xref_pos}\n%%EOF\n".encode("ascii")
    )
    return bytes(out)


@router.get("/api/admin/reports/pdf")
def download_pdf_report(
    time_filter: str = "all",
    concern_filter: str = "all",
    user: dict = Depends(require_role("admin")),
    db: Session = Depends(get_db),
):
    insights = _build_institutional_insights(db, time_filter=time_filter, concern_filter=concern_filter)
    lines = [
        f"MindBridge Institutional Well-being Report ({date.today().isoformat()})",
        f"Filters: time={time_filter} | concern={concern_filter}",
        "Privacy-Preserving Aggregate Summary (No individual student records)",
        "--------------------------------------------------------------------",
        f"Total Registered Students: {insights['total_students']}",
        f"Sample Size: {insights['sample_size']['checkins']} check-ins ({insights['sample_size']['unique_students']} unique students)",
        f"Approved Counsellors: {insights['total_counsellors']} | Active: {insights['active_counsellors']}",
        f"Approved Clubs: {insights['approved_clubs']} | Published Events: {insights['published_events']}",
        f"Event Registrations: {insights['event_registrations']} | Club Memberships: {insights['club_memberships']}",
        f"Appointments: {insights['appointments_total']} total ({insights['appointments_completed']} completed, {insights['appointments_pending']} pending)",
        f"Support Navigation Rate: {insights['support_navigation_rate']}%",
        f"Most Common Topic: {insights['common_concern']}",
        "",
        "Concern Distribution:",
    ]
    if insights["concern_distribution"]:
        for item in insights["concern_distribution"]:
            lines.append(f"  - {item['concern']}: {item['percentage']}%")
    else:
        lines.append("  - Insufficient reflections analyzed yet.")

    survey = insights["anonymous_survey_summary"]
    lines.append("")
    lines.append("Anonymous Well-being Pulse:")
    if survey.get("suppressed"):
        lines.append(f"  - {survey.get('message')}")
    else:
        lines.append(f"  - Responses: {survey['response_count']} | Avg Academic Pressure: {survey['avg_academic_pressure']}/5")
        lines.append(f"  - Needs Academic Mentoring: {survey['pct_needing_academic_mentoring']}% | Peer Interest: {survey['pct_interested_peer_support']}%")

    pdf_bytes = _build_minimal_pdf(lines)
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": "attachment; filename=mindbridge_institutional_report.pdf"},
    )
