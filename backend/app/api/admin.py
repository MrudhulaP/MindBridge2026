import csv
import io
import json
from datetime import date
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import Response, StreamingResponse
from pydantic import BaseModel, Field
from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from app.auth import require_role
from app.core.config import settings
from app.database import get_db
from app.models.campus import Club, ClubMembership, Event, EventRegistration
from app.models.counselling import Appointment
from app.models.system import AnonymousSurveyResponse, PlatformSetting
from app.models.users import ActivityLog, User
from app.models.wellbeing import (
    ModelPrediction,
    MoodCheckin,
    Recommendation,
    SupportResource,
)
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


class SettingsUpdateRequest(BaseModel):
    settings: dict[str, str]


class EventModerationRequest(BaseModel):
    status: str  # published | hidden | cancelled


def _build_institutional_insights(db: Session) -> dict:
    min_k = settings.min_group_size
    setting_row = db.get(PlatformSetting, "min_analytics_group_size")
    if setting_row:
        try:
            min_k = max(3, int(setting_row.value))
        except ValueError:
            pass

    students = db.scalars(select(User).where(User.role == "student")).all()
    counsellors = db.scalars(select(User).where(User.role == "counsellor")).all()
    clubs = db.scalars(select(Club)).all()
    events = db.scalars(select(Event)).all()
    checkins = db.scalars(select(MoodCheckin).order_by(MoodCheckin.checkin_date)).all()
    appointments = db.scalars(select(Appointment)).all()
    event_regs = db.scalars(select(EventRegistration).where(EventRegistration.status == "registered")).all()
    club_members = db.scalars(select(ClubMembership).where(ClubMembership.status == "approved")).all()
    recs = db.scalars(select(Recommendation)).all()
    nlp_preds = db.scalars(select(ModelPrediction).where(ModelPrediction.prediction_source == "nlp_tfidf")).all()

    # Weekly wellbeing & academic pressure trends
    weekly_buckets: dict[str, list[MoodCheckin]] = {}
    for c in checkins:
        d = date.fromisoformat(c.checkin_date)
        yr, wk, _ = d.isocalendar()
        weekly_buckets.setdefault(f"{yr}-W{wk:02d}", []).append(c)

    weekly_wellbeing = []
    for wk, items in sorted(weekly_buckets.items()):
        if len(items) >= min_k or len(weekly_buckets) <= 4:
            # Show weekly aggregate cleanly; suppress if single-user breakdown requested
            weekly_wellbeing.append(
                {
                    "week": wk,
                    "score": round(sum(i.well_being_score for i in items) / len(items), 2),
                    "academic_pressure": round(sum(i.academic_pressure for i in items) / len(items), 2),
                    "count": len(items),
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
    accepted_or_completed_recs = sum(1 for r in recs if r.accepted or r.completed or r.saved)
    support_nav_rate = round((accepted_or_completed_recs / len(recs)) * 100) if recs else 0
    common_concern = concern_distribution[0]["concern"] if concern_distribution else "Not enough data yet"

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
    survey_rows = db.scalars(select(AnonymousSurveyResponse)).all()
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

    return {
        "min_group_size": min_k,
        "total_students": len(students),
        "active_users": active_students_with_checkins,
        "total_checkins": len(checkins),
        "total_counsellors": len(counsellors),
        "approved_clubs": sum(1 for c in clubs if c.status == "approved"),
        "published_events": sum(1 for e in events if e.status == "published"),
        "event_registrations": len(event_regs),
        "club_memberships": len(club_members),
        "appointments_total": len(appointments),
        "appointments_completed": sum(1 for a in appointments if a.status == "COMPLETED"),
        "appointments_pending": sum(1 for a in appointments if a.status in {"REQUESTED", "RESCHEDULE_REQUESTED"}),
        "support_navigation_rate": support_nav_rate,
        "common_concern": common_concern,
        "weekly_wellbeing": weekly_wellbeing,
        "concern_distribution": concern_distribution,
        "department_breakdown": department_breakdown,
        "anonymous_survey_summary": survey_summary,
        "disclaimer": (
            "Aggregated & anonymized insights with small-group privacy suppression. "
            "Private reflections and counsellor clinical notes are never exposed here."
        ),
    }


@router.get("/api/trends")
def get_trends(user: dict = Depends(require_role("admin")), db: Session = Depends(get_db)):
    return _build_institutional_insights(db)


@router.get("/api/admin/insights")
def get_admin_insights(user: dict = Depends(require_role("admin")), db: Session = Depends(get_db)):
    return _build_institutional_insights(db)


@router.get("/api/admin/surveys/insights")
def get_survey_insights(user: dict = Depends(require_role("admin")), db: Session = Depends(get_db)):
    return _build_institutional_insights(db)["anonymous_survey_summary"]


@router.get("/api/admin/dashboard")
def admin_dashboard(user: dict = Depends(require_role("admin")), db: Session = Depends(get_db)):
    insights = _build_institutional_insights(db)
    pending_counsellors = db.scalars(
        select(User).where(User.role == "counsellor", User.status == "pending")
    ).all()
    pending_clubs = db.scalars(select(Club).where(Club.status == "pending")).all()
    return {
        "insights": insights,
        "pending_counsellor_approvals": len(pending_counsellors),
        "pending_club_approvals": len(pending_clubs),
    }


@router.get("/api/admin/students")
def admin_list_students(user: dict = Depends(require_role("admin")), db: Session = Depends(get_db)):
    students = db.scalars(select(User).where(User.role == "student").order_by(desc(User.created_at))).all()
    return {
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
    )
    db.add(res)
    db.commit()
    db.refresh(res)
    return {"id": res.id, "title": res.title}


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
def download_csv_report(user: dict = Depends(require_role("admin")), db: Session = Depends(get_db)):
    insights = _build_institutional_insights(db)
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(["MindBridge Institutional Summary Report", date.today().isoformat()])
    writer.writerow(["Metric", "Value"])
    for key in [
        "total_students",
        "active_users",
        "total_checkins",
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
def download_pdf_report(user: dict = Depends(require_role("admin")), db: Session = Depends(get_db)):
    insights = _build_institutional_insights(db)
    lines = [
        f"MindBridge Institutional Well-being Report ({date.today().isoformat()})",
        "Privacy-Preserving Aggregate Summary (No individual student records)",
        "--------------------------------------------------------------------",
        f"Total Registered Students: {insights['total_students']}",
        f"Students with Check-ins: {insights['active_users']}",
        f"Total Check-ins Recorded: {insights['total_checkins']}",
        f"Approved Counsellors: {insights['total_counsellors']}",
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
