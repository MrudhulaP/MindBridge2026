import json
from datetime import date, datetime, timezone
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import desc, or_, select
from sqlalchemy.orm import Session

from app.auth import current_user, require_role
from app.database import get_db
from app.models.counselling import (
    Appointment,
    CounsellingNote,
    CounsellorAvailability,
    FollowUp,
    SupportPlan,
)
from app.models.users import (
    ConsentRecord,
    CounsellorProfile,
    StudentProfile,
    User,
)
from app.models.wellbeing import MoodCheckin, StudentReflection, SupportJourneyEvent
from app.services.audit import log_activity
from app.services.notifications import create_notification
from app.services.recommendations import record_journey_step

router = APIRouter(tags=["Counsellors & Appointments"])


class AppointmentCreateRequest(BaseModel):
    counsellor_id: Optional[str] = None
    counselor: Optional[str] = Field(default=None, min_length=2, max_length=120)
    preferred_date: str
    preferred_time: str = Field(min_length=1, max_length=48)
    reason: str = Field(default="General well-being support", max_length=160)
    mode: str = Field(default="in-person")
    message: str = Field(default="", max_length=2000)


class StudentAppointmentActionRequest(BaseModel):
    action: str  # cancel | reschedule
    preferred_date: Optional[str] = None
    preferred_time: Optional[str] = None
    message: Optional[str] = Field(default=None, max_length=1000)


class CounsellorAppointmentActionRequest(BaseModel):
    action: str  # confirm | reject | suggest_slot | complete | cancel
    response_message: str = Field(default="", max_length=1000)
    suggested_date: Optional[str] = None
    suggested_time: Optional[str] = None
    private_notes: Optional[str] = Field(default=None, max_length=4000)


class AvailabilityCreateRequest(BaseModel):
    day_of_week: int = Field(ge=0, le=6)
    specific_date: str = Field(default="", max_length=10)
    start_time: str = Field(min_length=4, max_length=16)
    end_time: str = Field(min_length=4, max_length=16)
    is_blocked: bool = False


class CounsellorFollowUpRequest(BaseModel):
    student_id: str
    due_date: str
    frequency: str = Field(default="one_time")
    prompt_message: str = Field(default="Checking in on how your week is going.", max_length=500)
    counsellor_notes: str = Field(default="", max_length=2000)


class CounsellorFollowUpUpdateRequest(BaseModel):
    status: Optional[str] = None  # pending | completed | disabled
    due_date: Optional[str] = None
    frequency: Optional[str] = None
    prompt_message: Optional[str] = Field(default=None, max_length=500)
    counsellor_notes: Optional[str] = Field(default=None, max_length=2000)


class SupportPlanCreateRequest(BaseModel):
    student_id: str
    title: str = Field(min_length=2, max_length=160)
    student_visible_summary: str = Field(default="", max_length=3000)
    suggested_activities: List[str] = Field(default_factory=list)
    goals: List[dict] = Field(default_factory=list)
    academic_referrals: str = Field(default="", max_length=1000)
    peer_recommendations: str = Field(default="", max_length=1000)
    checkin_cadence: str = Field(default="Weekly", max_length=48)
    outcome_notes: str = Field(default="", max_length=2000)
    counsellor_private_notes: str = Field(default="", max_length=4000)


class SupportPlanUpdateRequest(BaseModel):
    title: Optional[str] = Field(default=None, min_length=2, max_length=160)
    student_visible_summary: Optional[str] = Field(default=None, max_length=3000)
    suggested_activities: Optional[List[str]] = None
    goals: Optional[List[dict]] = None
    academic_referrals: Optional[str] = Field(default=None, max_length=1000)
    peer_recommendations: Optional[str] = Field(default=None, max_length=1000)
    checkin_cadence: Optional[str] = Field(default=None, max_length=48)
    outcome_notes: Optional[str] = Field(default=None, max_length=2000)
    counsellor_private_notes: Optional[str] = Field(default=None, max_length=4000)
    status: Optional[str] = None  # active | completed | paused


class CounsellingNoteCreateRequest(BaseModel):
    student_id: str
    appointment_id: Optional[str] = None
    title: str = Field(default="Session note", min_length=2, max_length=160)
    content: str = Field(min_length=2, max_length=6000)
    tags: List[str] = Field(default_factory=list)


class CounsellingNoteUpdateRequest(BaseModel):
    title: Optional[str] = Field(default=None, min_length=2, max_length=160)
    content: Optional[str] = Field(default=None, min_length=2, max_length=6000)
    tags: Optional[List[str]] = None


class CounsellorScheduleAppointmentRequest(BaseModel):
    student_id: str
    preferred_date: str
    preferred_time: str = Field(min_length=1, max_length=48)
    reason: str = Field(default="Counselling follow-up session", max_length=160)
    mode: str = Field(default="in-person")
    response_message: str = Field(default="", max_length=1000)


class CounsellorJourneyAddRequest(BaseModel):
    step_key: str = Field(default="support", max_length=48)
    title: str = Field(min_length=2, max_length=160)
    detail: str = Field(default="", max_length=500)


def _authorized_student_ids(db: Session, counsellor_id: str) -> set[str]:
    assigned = db.scalars(
        select(StudentProfile.user_id).where(StudentProfile.assigned_counsellor_id == counsellor_id)
    ).all()
    requested = db.scalars(
        select(Appointment.student_id).where(Appointment.counsellor_user_id == counsellor_id)
    ).all()
    return set(assigned) | set(requested)


def _student_consent_map(db: Session, student_id: str) -> dict[str, bool]:
    rows = db.scalars(select(ConsentRecord).where(ConsentRecord.student_id == student_id)).all()
    return {r.scope: r.granted for r in rows}


# ---------------------------------------------------------------------------
# Public / Student Counsellor Directory & Appointments
# ---------------------------------------------------------------------------

@router.get("/api/counsellors")
def list_approved_counsellors(user: dict = Depends(current_user), db: Session = Depends(get_db)):
    counsellors = db.scalars(
        select(User).where(User.role == "counsellor", User.status == "active")
    ).all()
    result = []
    for c in counsellors:
        prof = c.counsellor_profile
        if prof is None or not prof.is_approved:
            continue
        slots = db.scalars(
            select(CounsellorAvailability).where(
                CounsellorAvailability.counsellor_id == c.id,
                CounsellorAvailability.is_blocked.is_(False),
            )
        ).all()
        result.append(
            {
                "id": c.id,
                "name": c.name,
                "email": c.email,
                "designation": prof.designation,
                "department": prof.department,
                "areas_of_support": json.loads(prof.areas_of_support_json or "[]"),
                "availability_summary": prof.availability_summary,
                "contact_info": prof.contact_info,
                "profile_picture_url": prof.profile_picture_url,
                "bio": prof.bio,
                "slots": [
                    {
                        "id": s.id,
                        "day_of_week": s.day_of_week,
                        "specific_date": s.specific_date,
                        "start_time": s.start_time,
                        "end_time": s.end_time,
                    }
                    for s in slots
                ],
            }
        )
    return {"counsellors": result}


@router.get("/api/counsellors/{counsellor_id}/slots")
def get_counsellor_date_slots(
    counsellor_id: str,
    date_str: str,
    user: dict = Depends(current_user),
    db: Session = Depends(get_db),
):
    try:
        target_date = date.fromisoformat(date_str)
    except ValueError:
        raise HTTPException(status_code=422, detail="Provide a valid YYYY-MM-DD date.")

    counsellor = db.get(User, counsellor_id)
    if counsellor is None or counsellor.role != "counsellor" or counsellor.status != "active":
        raise HTTPException(status_code=404, detail="Counsellor not found.")

    dow = target_date.weekday()
    slots = db.scalars(
        select(CounsellorAvailability).where(CounsellorAvailability.counsellor_id == counsellor_id)
    ).all()

    is_date_blocked = any(s.is_blocked and s.specific_date == date_str for s in slots)
    if is_date_blocked:
        return {"date": date_str, "is_blocked": True, "available_slots": [], "booked_slots": []}

    matching = [
        s for s in slots
        if not s.is_blocked and (s.specific_date == date_str or (not s.specific_date and s.day_of_week == dow))
    ]

    # Generate 45-min / hourly bookable labels from windows
    candidate_times: list[str] = []
    for s in matching:
        try:
            sh, sm = map(int, s.start_time.split(":"))
            eh, em = map(int, s.end_time.split(":"))
            cur = sh * 60 + sm
            end = eh * 60 + em
            while cur + 45 <= end:
                hh, mm = divmod(cur, 60)
                ampm = "AM" if hh < 12 else "PM"
                disp_h = hh if 1 <= hh <= 12 else (12 if hh % 12 == 0 else hh % 12)
                label = f"{disp_h:02d}:{mm:02d} {ampm}"
                if label not in candidate_times:
                    candidate_times.append(label)
                cur += 60
        except ValueError:
            label = f"{s.start_time} - {s.end_time}"
            if label not in candidate_times:
                candidate_times.append(label)

    booked = {
        a.preferred_time
        for a in db.scalars(
            select(Appointment).where(
                Appointment.counsellor_user_id == counsellor_id,
                Appointment.preferred_date == date_str,
                Appointment.status.in_(["REQUESTED", "CONFIRMED", "RESCHEDULE_REQUESTED"]),
            )
        ).all()
    }
    return {
        "date": date_str,
        "is_blocked": False,
        "available_slots": [t for t in candidate_times if t not in booked],
        "booked_slots": sorted(booked),
    }


@router.post("/api/appointments", status_code=201)
def create_appointment(
    data: AppointmentCreateRequest,
    user: dict = Depends(require_role("student")),
    db: Session = Depends(get_db),
):
    try:
        pref_date = date.fromisoformat(data.preferred_date)
    except ValueError:
        raise HTTPException(status_code=422, detail="Choose a valid appointment date.")
    if pref_date < date.today():
        raise HTTPException(status_code=422, detail="Choose today or a future date.")

    preferred_time = data.preferred_time.strip()
    if not preferred_time:
        raise HTTPException(status_code=422, detail="Choose a preferred time.")

    counsellor_user = None
    if data.counsellor_id:
        counsellor_user = db.get(User, data.counsellor_id)
        if counsellor_user is None or counsellor_user.role != "counsellor" or counsellor_user.status != "active":
            raise HTTPException(status_code=404, detail="Selected counsellor is not available.")
    else:
        # Match by name or assign first approved counsellor if general service selected
        if data.counselor:
            counsellor_user = db.scalar(
                select(User).where(User.role == "counsellor", User.status == "active", User.name == data.counselor.strip())
            )
        if counsellor_user is None:
            counsellor_user = db.scalar(select(User).where(User.role == "counsellor", User.status == "active"))

    counselor_name = (
        counsellor_user.name
        if counsellor_user
        else (data.counselor or "Student Counselling Services").strip()
    )

    # Prevent double-booking on the same counsellor, date, and time
    if counsellor_user:
        conflict = db.scalar(
            select(Appointment).where(
                Appointment.counsellor_user_id == counsellor_user.id,
                Appointment.preferred_date == pref_date.isoformat(),
                Appointment.preferred_time == preferred_time,
                Appointment.status.in_(["REQUESTED", "CONFIRMED", "RESCHEDULE_REQUESTED"]),
            )
        )
        if conflict is not None:
            raise HTTPException(
                status_code=409,
                detail="This time slot is already reserved with the selected counsellor. Please pick another slot.",
            )

        blocked = db.scalar(
            select(CounsellorAvailability).where(
                CounsellorAvailability.counsellor_id == counsellor_user.id,
                CounsellorAvailability.is_blocked.is_(True),
                CounsellorAvailability.specific_date == pref_date.isoformat(),
            )
        )
        if blocked is not None:
            raise HTTPException(
                status_code=409,
                detail="The counsellor is unavailable on that date. Please choose another date.",
            )

    appt = Appointment(
        student_id=user["sub"],
        counsellor_user_id=counsellor_user.id if counsellor_user else None,
        counselor_name=counselor_name,
        preferred_date=pref_date.isoformat(),
        preferred_time=preferred_time,
        reason=data.reason.strip() or "General well-being support",
        mode="online" if data.mode == "online" else "in-person",
        message=data.message.strip(),
        status="REQUESTED",
    )
    db.add(appt)
    db.flush()

    record_journey_step(
        db,
        student_id=user["sub"],
        step_key="connect",
        title=f"Appointment requested with {counselor_name}",
        detail=f"{appt.preferred_date} · {appt.preferred_time} ({appt.mode})",
        reference_type="appointment",
        reference_id=appt.id,
    )
    if counsellor_user:
        create_notification(
            db,
            user_id=counsellor_user.id,
            category="appointment",
            title="New appointment request",
            message=f"{user['name']} requested a {appt.mode} session on {appt.preferred_date} ({appt.preferred_time}).",
            link="/counsellor/appointments",
        )
    log_activity(db, user_id=user["sub"], actor_role="student", action="appointment_requested", target_type="appointment", target_id=appt.id)
    db.commit()
    return {
        "id": appt.id,
        "status": appt.status,
        "counselor": appt.counselor_name,
        "counsellor_id": appt.counsellor_user_id,
        "preferred_date": appt.preferred_date,
        "preferred_time": appt.preferred_time,
        "mode": appt.mode,
        "message": "Your appointment request has been sent.",
    }


@router.get("/api/appointments")
def list_appointments(
    status: Optional[str] = None,
    limit: int = 100,
    offset: int = 0,
    user: dict = Depends(current_user),
    db: Session = Depends(get_db),
):
    role = user.get("role")
    safe_limit = max(1, min(limit, 200))
    safe_offset = max(0, offset)

    def _apply_status_filter(items: list[Appointment]) -> list[Appointment]:
        if not status or status.lower() == "all":
            return items
        norm = status.strip().lower()
        if norm == "pending":
            return [a for a in items if a.status in {"REQUESTED", "RESCHEDULE_REQUESTED"}]
        if norm == "scheduled":
            return [a for a in items if a.status == "CONFIRMED"]
        if norm == "completed":
            return [a for a in items if a.status == "COMPLETED"]
        if norm == "cancelled":
            return [a for a in items if a.status == "CANCELLED"]
        return [a for a in items if a.status.lower() == norm]

    if role in {"admin", "super_admin"}:
        all_rows = _apply_status_filter(db.scalars(select(Appointment).order_by(desc(Appointment.created_at))).all())
        rows = all_rows[safe_offset:safe_offset + safe_limit]
        users = {u.id: u for u in db.scalars(select(User)).all()}
        return {
            "total": len(all_rows),
            "appointments": [
                {
                    "id": a.id,
                    "student_id": a.student_id,
                    "student_name": users[a.student_id].name if a.student_id in users else "Student",
                    "student_email": users[a.student_id].email if a.student_id in users else "",
                    "counsellor_id": a.counsellor_user_id,
                    "counselor": a.counselor_name,
                    "preferred_date": a.preferred_date,
                    "preferred_time": a.preferred_time,
                    "reason": a.reason,
                    "mode": a.mode,
                    "counsellor_response": a.counsellor_response,
                    "status": a.status,
                    "created_at": a.created_at.isoformat(),
                }
                for a in rows
            ]
        }
    if role == "student":
        all_rows = _apply_status_filter(
            db.scalars(select(Appointment).where(Appointment.student_id == user["sub"]).order_by(desc(Appointment.created_at))).all()
        )
        rows = all_rows[safe_offset:safe_offset + safe_limit]
        return {
            "total": len(all_rows),
            "appointments": [
                {
                    "id": a.id,
                    "counsellor_id": a.counsellor_user_id,
                    "counselor": a.counselor_name,
                    "preferred_date": a.preferred_date,
                    "preferred_time": a.preferred_time,
                    "reason": a.reason,
                    "mode": a.mode,
                    "message": a.message,
                    "status": a.status,
                    "counsellor_response": a.counsellor_response,
                    "suggested_date": a.suggested_date,
                    "suggested_time": a.suggested_time,
                    "created_at": a.created_at.isoformat(),
                }
                for a in rows
            ]
        }
    if role == "counsellor":
        all_rows = _apply_status_filter(
            db.scalars(
                select(Appointment)
                .where(or_(Appointment.counsellor_user_id == user["sub"], Appointment.counsellor_user_id.is_(None)))
                .order_by(desc(Appointment.created_at))
            ).all()
        )
        rows = all_rows[safe_offset:safe_offset + safe_limit]
        users = {u.id: u for u in db.scalars(select(User)).all()}
        return {
            "total": len(all_rows),
            "appointments": [
                {
                    "id": a.id,
                    "student_id": a.student_id,
                    "student_name": users[a.student_id].name if a.student_id in users else "Student",
                    "student_email": users[a.student_id].email if a.student_id in users else "",
                    "counselor": a.counselor_name,
                    "preferred_date": a.preferred_date,
                    "preferred_time": a.preferred_time,
                    "reason": a.reason,
                    "mode": a.mode,
                    "message": a.message,
                    "status": a.status,
                    "counsellor_response": a.counsellor_response,
                    "suggested_date": a.suggested_date,
                    "suggested_time": a.suggested_time,
                    "private_notes": a.private_notes,
                    "created_at": a.created_at.isoformat(),
                }
                for a in rows
            ]
        }
    raise HTTPException(status_code=403, detail="You do not have permission to access appointments.")


@router.patch("/api/appointments/{appointment_id}/student")
def student_update_appointment(
    appointment_id: str,
    data: StudentAppointmentActionRequest,
    user: dict = Depends(require_role("student")),
    db: Session = Depends(get_db),
):
    appt = db.get(Appointment, appointment_id)
    if appt is None or appt.student_id != user["sub"]:
        raise HTTPException(status_code=404, detail="Appointment not found.")

    if data.action == "cancel":
        appt.status = "CANCELLED"
        if appt.counsellor_user_id:
            create_notification(
                db,
                user_id=appt.counsellor_user_id,
                category="appointment",
                title="Appointment cancelled by student",
                message=f"{user['name']} cancelled the appointment scheduled for {appt.preferred_date} ({appt.preferred_time}).",
                link="/counsellor/appointments",
            )
    elif data.action == "reschedule":
        if not data.preferred_date or not data.preferred_time:
            raise HTTPException(status_code=422, detail="Provide a new preferred date and time.")
        try:
            new_date = date.fromisoformat(data.preferred_date)
        except ValueError:
            raise HTTPException(status_code=422, detail="Invalid date format.")
        if new_date < date.today():
            raise HTTPException(status_code=422, detail="Choose today or a future date.")
        appt.preferred_date = new_date.isoformat()
        appt.preferred_time = data.preferred_time.strip()
        appt.status = "RESCHEDULE_REQUESTED"
        if data.message is not None:
            appt.message = data.message.strip()
        if appt.counsellor_user_id:
            create_notification(
                db,
                user_id=appt.counsellor_user_id,
                category="appointment",
                title="Appointment reschedule requested",
                message=f"{user['name']} requested to move their session to {appt.preferred_date} ({appt.preferred_time}).",
                link="/counsellor/appointments",
            )
    else:
        raise HTTPException(status_code=422, detail="Unsupported action.")

    db.commit()
    return {"id": appt.id, "status": appt.status, "preferred_date": appt.preferred_date, "preferred_time": appt.preferred_time}


# ---------------------------------------------------------------------------
# Counsellor Portal Endpoints
# ---------------------------------------------------------------------------

@router.get("/api/counsellor/dashboard")
def counsellor_dashboard(user: dict = Depends(require_role("counsellor")), db: Session = Depends(get_db)):
    cid = user["sub"]
    authorized_ids = _authorized_student_ids(db, cid)
    appts = db.scalars(
        select(Appointment)
        .where(or_(Appointment.counsellor_user_id == cid, Appointment.counsellor_user_id.is_(None)))
        .order_by(desc(Appointment.created_at))
    ).all()
    today_iso = date.today().isoformat()
    pending = [a for a in appts if a.status in {"REQUESTED", "RESCHEDULE_REQUESTED"}]
    upcoming = [a for a in appts if a.status == "CONFIRMED" and a.preferred_date >= today_iso]
    completed = [a for a in appts if a.status == "COMPLETED"]
    followups = db.scalars(
        select(FollowUp).where(FollowUp.counsellor_id == cid, FollowUp.status == "pending")
    ).all()
    users = {u.id: u for u in db.scalars(select(User)).all()}

    # Recent consented support alerts (check-ins needing higher support)
    consented_high = []
    if authorized_ids:
        for sid in authorized_ids:
            if _student_consent_map(db, sid).get("share_checkins_with_counsellor", False):
                latest = db.scalar(
                    select(MoodCheckin).where(MoodCheckin.student_id == sid).order_by(desc(MoodCheckin.created_at))
                )
                if latest and latest.support_level in {"High", "Moderate"}:
                    consented_high.append(
                        {
                            "student_id": sid,
                            "student_name": users[sid].name if sid in users else "Student",
                            "checkin_date": latest.checkin_date,
                            "support_level": latest.support_level,
                            "well_being_score": latest.well_being_score,
                        }
                    )

    return {
        "stats": {
            "assigned_students": len(authorized_ids),
            "pending_requests": len(pending),
            "upcoming_sessions": len(upcoming),
            "due_followups": len(followups),
            "completed_sessions": len(completed),
        },
        "upcoming_appointments": [
            {
                "id": a.id,
                "student_id": a.student_id,
                "student_name": users[a.student_id].name if a.student_id in users else "Student",
                "preferred_date": a.preferred_date,
                "preferred_time": a.preferred_time,
                "mode": a.mode,
                "reason": a.reason,
                "status": a.status,
            }
            for a in upcoming[:6]
        ],
        "pending_appointments": [
            {
                "id": a.id,
                "student_id": a.student_id,
                "student_name": users[a.student_id].name if a.student_id in users else "Student",
                "preferred_date": a.preferred_date,
                "preferred_time": a.preferred_time,
                "mode": a.mode,
                "reason": a.reason,
                "status": a.status,
            }
            for a in pending[:6]
        ],
        "due_followups": [
            {
                "id": f.id,
                "student_id": f.student_id,
                "student_name": users[f.student_id].name if f.student_id in users else "Student",
                "due_date": f.due_date,
                "prompt_message": f.prompt_message,
            }
            for f in followups[:6]
        ],
        "recent_support_requests": [
            *[
                {
                    "type": "appointment",
                    "id": a.id,
                    "student_id": a.student_id,
                    "student_name": users[a.student_id].name if a.student_id in users else "Student",
                    "title": a.reason,
                    "date": a.preferred_date,
                    "detail": f"{a.preferred_time} · {a.mode}",
                    "status": a.status,
                }
                for a in pending[:4]
            ],
            *[
                {
                    "type": "checkin_alert",
                    "id": item["student_id"],
                    "student_id": item["student_id"],
                    "student_name": item["student_name"],
                    "title": f"{item['support_level']} support check-in",
                    "date": item["checkin_date"],
                    "detail": f"Well-being {item['well_being_score']}/5 (consented)",
                    "status": item["support_level"],
                }
                for item in consented_high[:4]
            ],
        ],
    }


@router.get("/api/counsellor/students")
def counsellor_my_students(user: dict = Depends(require_role("counsellor")), db: Session = Depends(get_db)):
    cid = user["sub"]
    authorized_ids = _authorized_student_ids(db, cid)
    if not authorized_ids:
        return {"students": []}

    students = db.scalars(select(User).where(User.id.in_(authorized_ids))).all()
    results = []
    for stu in students:
        sp = stu.student_profile
        consents = _student_consent_map(db, stu.id)
        share_checkins = consents.get("share_checkins_with_counsellor", False)
        latest_checkin = None
        if share_checkins:
            latest = db.scalar(
                select(MoodCheckin).where(MoodCheckin.student_id == stu.id).order_by(desc(MoodCheckin.created_at))
            )
            if latest:
                latest_checkin = {
                    "mood": latest.mood_label,
                    "support_level": latest.support_level,
                    "well_being_score": latest.well_being_score,
                    "checkin_date": latest.checkin_date,
                }
        appts = db.scalars(
            select(Appointment)
            .where(Appointment.student_id == stu.id, Appointment.counsellor_user_id == cid)
            .order_by(desc(Appointment.preferred_date))
        ).all()
        results.append(
            {
                "id": stu.id,
                "name": stu.name,
                "email": stu.email,
                "usn": sp.usn if sp else "",
                "department": sp.department if sp else "",
                "year_of_study": sp.year_of_study if sp else 1,
                "consent_share_checkins": share_checkins,
                "consent_share_reflections": consents.get("share_reflections_with_counsellor", False),
                "latest_checkin": latest_checkin,
                "appointment_count": len(appts),
                "last_appointment_status": appts[0].status if appts else None,
            }
        )
    return {"students": results}


@router.get("/api/counsellor/students/{student_id}")
def counsellor_student_detail(
    student_id: str,
    user: dict = Depends(require_role("counsellor")),
    db: Session = Depends(get_db),
):
    cid = user["sub"]
    if student_id not in _authorized_student_ids(db, cid):
        raise HTTPException(status_code=403, detail="You are only permitted to view students assigned to you or requesting support.")

    stu = db.get(User, student_id)
    if stu is None or stu.role != "student":
        raise HTTPException(status_code=404, detail="Student not found.")

    consents = _student_consent_map(db, stu.id)
    checkins = []
    if consents.get("share_checkins_with_counsellor", False):
        rows = db.scalars(
            select(MoodCheckin).where(MoodCheckin.student_id == stu.id).order_by(desc(MoodCheckin.created_at)).limit(15)
        ).all()
        checkins = [
            {
                "id": c.id,
                "checkin_date": c.checkin_date,
                "mood": c.mood_label,
                "academic_pressure": c.academic_pressure,
                "stress_level": c.stress_level,
                "sleep_quality": c.sleep_quality,
                "well_being_score": c.well_being_score,
                "support_level": c.support_level,
            }
            for c in rows
        ]

    shared_reflections = []
    if consents.get("share_reflections_with_counsellor", False):
        refs = db.scalars(
            select(StudentReflection)
            .where(StudentReflection.student_id == stu.id, StudentReflection.is_shared_with_counsellor.is_(True))
            .order_by(desc(StudentReflection.created_at))
            .limit(10)
        ).all()
        shared_reflections = [
            {
                "id": r.id,
                "title": r.title,
                "content": r.content,
                "category": r.selected_category,
                "created_at": r.created_at.isoformat(),
            }
            for r in refs
        ]

    sp = stu.student_profile
    appts = db.scalars(
        select(Appointment)
        .where(Appointment.student_id == stu.id, Appointment.counsellor_user_id == cid)
        .order_by(desc(Appointment.preferred_date))
    ).all()
    plans = db.scalars(
        select(SupportPlan)
        .where(SupportPlan.student_id == stu.id, SupportPlan.counsellor_id == cid)
        .order_by(desc(SupportPlan.created_at))
    ).all()
    followups = db.scalars(
        select(FollowUp)
        .where(FollowUp.student_id == stu.id, FollowUp.counsellor_id == cid)
        .order_by(desc(FollowUp.created_at))
    ).all()
    notes = db.scalars(
        select(CounsellingNote)
        .where(CounsellingNote.student_id == stu.id, CounsellingNote.counsellor_id == cid)
        .order_by(desc(CounsellingNote.updated_at))
    ).all()
    journey = db.scalars(
        select(SupportJourneyEvent)
        .where(SupportJourneyEvent.student_id == stu.id)
        .order_by(desc(SupportJourneyEvent.created_at))
        .limit(20)
    ).all()

    return {
        "student": {
            "id": stu.id,
            "name": stu.name,
            "email": stu.email,
            "usn": sp.usn if sp else "",
            "department": sp.department if sp else "",
            "year_of_study": sp.year_of_study if sp else 1,
            "semester": sp.semester if sp else 1,
        },
        "consents": consents,
        "checkins": checkins,
        "shared_reflections": shared_reflections,
        "appointments": [
            {
                "id": a.id,
                "preferred_date": a.preferred_date,
                "preferred_time": a.preferred_time,
                "reason": a.reason,
                "mode": a.mode,
                "status": a.status,
                "counsellor_response": a.counsellor_response,
            }
            for a in appts
        ],
        "support_plans": [
            {
                "id": p.id,
                "title": p.title,
                "student_visible_summary": p.student_visible_summary,
                "suggested_activities": json.loads(p.suggested_activities_json or "[]"),
                "goals": json.loads(p.goals_json or "[]"),
                "outcome_notes": p.outcome_notes,
                "checkin_cadence": p.checkin_cadence,
                "status": p.status,
                "created_at": p.created_at.isoformat(),
            }
            for p in plans
        ],
        "followups": [
            {
                "id": f.id,
                "due_date": f.due_date,
                "frequency": f.frequency,
                "prompt_message": f.prompt_message,
                "status": f.status,
                "counsellor_notes": f.counsellor_notes,
            }
            for f in followups
        ],
        "private_notes": [
            {
                "id": n.id,
                "title": n.title,
                "content": n.content,
                "tags": json.loads(n.tags_json or "[]"),
                "appointment_id": n.appointment_id,
                "updated_at": n.updated_at.isoformat(),
            }
            for n in notes
        ],
        "journey": [
            {
                "id": j.id,
                "step_key": j.step_key,
                "title": j.title,
                "detail": j.detail,
                "created_at": j.created_at.isoformat(),
            }
            for j in journey
        ],
    }


@router.post("/api/counsellor/students/{student_id}/journey", status_code=201)
def counsellor_add_journey_event(
    student_id: str,
    data: CounsellorJourneyAddRequest,
    user: dict = Depends(require_role("counsellor")),
    db: Session = Depends(get_db),
):
    if student_id not in _authorized_student_ids(db, user["sub"]):
        raise HTTPException(status_code=403, detail="Not authorized for this student.")
    record_journey_step(
        db,
        student_id=student_id,
        step_key=data.step_key,
        title=data.title.strip(),
        detail=data.detail.strip(),
        reference_type="counsellor",
        reference_id=user["sub"],
    )
    create_notification(
        db,
        user_id=student_id,
        category="support",
        title="Support journey updated",
        message=f"{user['name']} added a support milestone: {data.title.strip()}.",
        link="/progress",
    )
    db.commit()
    return {"recorded": True}


@router.post("/api/counsellor/appointments", status_code=201)
def counsellor_schedule_appointment(
    data: CounsellorScheduleAppointmentRequest,
    user: dict = Depends(require_role("counsellor")),
    db: Session = Depends(get_db),
):
    if data.student_id not in _authorized_student_ids(db, user["sub"]):
        raise HTTPException(status_code=403, detail="You can only schedule appointments with assigned or requesting students.")
    try:
        pref_date = date.fromisoformat(data.preferred_date)
    except ValueError:
        raise HTTPException(status_code=422, detail="Choose a valid date.")

    conflict = db.scalar(
        select(Appointment).where(
            Appointment.counsellor_user_id == user["sub"],
            Appointment.preferred_date == pref_date.isoformat(),
            Appointment.preferred_time == data.preferred_time.strip(),
            Appointment.status.in_(["REQUESTED", "CONFIRMED", "RESCHEDULE_REQUESTED"]),
        )
    )
    if conflict:
        raise HTTPException(status_code=409, detail="You already have an active appointment in that slot.")

    appt = Appointment(
        student_id=data.student_id,
        counsellor_user_id=user["sub"],
        counselor_name=user["name"],
        preferred_date=pref_date.isoformat(),
        preferred_time=data.preferred_time.strip(),
        reason=data.reason.strip() or "Counselling session",
        mode="online" if data.mode == "online" else "in-person",
        counsellor_response=data.response_message.strip(),
        status="CONFIRMED",
    )
    db.add(appt)
    db.flush()
    create_notification(
        db,
        user_id=data.student_id,
        category="appointment",
        title="Counselling session scheduled",
        message=f"{user['name']} scheduled a {appt.mode} session on {appt.preferred_date} ({appt.preferred_time}).",
        link="/appointments",
    )
    record_journey_step(
        db,
        student_id=data.student_id,
        step_key="connect",
        title=f"Session scheduled with {user['name']}",
        detail=f"{appt.preferred_date} · {appt.preferred_time}",
        reference_type="appointment",
        reference_id=appt.id,
    )
    db.commit()
    return {"id": appt.id, "status": appt.status, "preferred_date": appt.preferred_date, "preferred_time": appt.preferred_time}


@router.patch("/api/counsellor/appointments/{appointment_id}")
def counsellor_update_appointment(
    appointment_id: str,
    data: CounsellorAppointmentActionRequest,
    user: dict = Depends(require_role("counsellor")),
    db: Session = Depends(get_db),
):
    appt = db.get(Appointment, appointment_id)
    if appt is None:
        raise HTTPException(status_code=404, detail="Appointment not found.")
    if appt.counsellor_user_id and appt.counsellor_user_id != user["sub"]:
        raise HTTPException(status_code=403, detail="This appointment belongs to another counsellor.")

    appt.counsellor_user_id = user["sub"]
    appt.counselor_name = user["name"]

    if data.private_notes is not None:
        appt.private_notes = data.private_notes.strip()
    if data.response_message:
        appt.counsellor_response = data.response_message.strip()

    notif_title = ""
    notif_msg = ""

    if data.action == "confirm":
        conflict = db.scalar(
            select(Appointment).where(
                Appointment.id != appt.id,
                Appointment.counsellor_user_id == user["sub"],
                Appointment.preferred_date == appt.preferred_date,
                Appointment.preferred_time == appt.preferred_time,
                Appointment.status == "CONFIRMED",
            )
        )
        if conflict is not None:
            raise HTTPException(status_code=409, detail="You already have a confirmed appointment at this date and time.")
        appt.status = "CONFIRMED"
        notif_title = "Counselling appointment confirmed"
        notif_msg = f"Your session with {user['name']} on {appt.preferred_date} ({appt.preferred_time}) is confirmed."
    elif data.action == "reject":
        if not data.response_message.strip():
            raise HTTPException(status_code=422, detail="Please include a brief explanation when declining a request.")
        appt.status = "CANCELLED"
        notif_title = "Appointment slot unavailable"
        notif_msg = f"{user['name']} could not confirm {appt.preferred_date} ({appt.preferred_time}): {data.response_message.strip()}"
    elif data.action == "suggest_slot":
        if not data.suggested_date or not data.suggested_time:
            raise HTTPException(status_code=422, detail="Suggested date and time are required.")
        try:
            sugg_date = date.fromisoformat(data.suggested_date)
        except ValueError:
            raise HTTPException(status_code=422, detail="Choose a valid suggested date.")
        if sugg_date < date.today():
            raise HTTPException(status_code=422, detail="Suggested date must be today or in the future.")
        conflict = db.scalar(
            select(Appointment).where(
                Appointment.id != appt.id,
                Appointment.counsellor_user_id == user["sub"],
                Appointment.preferred_date == sugg_date.isoformat(),
                Appointment.preferred_time == data.suggested_time.strip(),
                Appointment.status == "CONFIRMED",
            )
        )
        if conflict is not None:
            raise HTTPException(status_code=409, detail="That suggested slot conflicts with an already confirmed appointment.")
        appt.suggested_date = sugg_date.isoformat()
        appt.suggested_time = data.suggested_time.strip()
        appt.status = "RESCHEDULE_REQUESTED"
        notif_title = "New appointment time suggested"
        notif_msg = f"{user['name']} suggested moving your session to {appt.suggested_date} ({appt.suggested_time})."
    elif data.action == "complete":
        appt.status = "COMPLETED"
        record_journey_step(
            db,
            student_id=appt.student_id,
            step_key="support",
            title=f"Counselling session completed with {user['name']}",
            detail=appt.reason,
            reference_type="appointment",
            reference_id=appt.id,
        )
        notif_title = "Session marked completed"
        notif_msg = f"Your counselling session with {user['name']} has been marked completed."
    elif data.action == "cancel":
        appt.status = "CANCELLED"
        notif_title = "Appointment cancelled"
        notif_msg = f"Your appointment on {appt.preferred_date} ({appt.preferred_time}) was cancelled."
    else:
        raise HTTPException(status_code=422, detail="Unsupported action.")

    if notif_title:
        create_notification(
            db,
            user_id=appt.student_id,
            category="appointment",
            title=notif_title,
            message=notif_msg,
            link="/appointments",
        )
    log_activity(
        db,
        user_id=user["sub"],
        actor_role="counsellor",
        action=f"appointment_{data.action}",
        target_type="appointment",
        target_id=appt.id,
    )
    db.commit()
    return {"id": appt.id, "status": appt.status, "suggested_date": appt.suggested_date, "suggested_time": appt.suggested_time}


@router.get("/api/counsellor/availability")
def get_counsellor_availability(user: dict = Depends(require_role("counsellor")), db: Session = Depends(get_db)):
    rows = db.scalars(
        select(CounsellorAvailability).where(CounsellorAvailability.counsellor_id == user["sub"]).order_by(CounsellorAvailability.day_of_week, CounsellorAvailability.start_time)
    ).all()
    return {
        "availability": [
            {
                "id": r.id,
                "day_of_week": r.day_of_week,
                "specific_date": r.specific_date,
                "start_time": r.start_time,
                "end_time": r.end_time,
                "is_blocked": r.is_blocked,
            }
            for r in rows
        ]
    }


@router.post("/api/counsellor/availability", status_code=201)
def add_counsellor_availability(
    data: AvailabilityCreateRequest,
    user: dict = Depends(require_role("counsellor")),
    db: Session = Depends(get_db),
):
    if data.start_time >= data.end_time and not data.is_blocked:
        raise HTTPException(status_code=422, detail="End time must be after start time.")
    existing = db.scalars(
        select(CounsellorAvailability).where(
            CounsellorAvailability.counsellor_id == user["sub"],
            CounsellorAvailability.day_of_week == data.day_of_week,
            CounsellorAvailability.specific_date == data.specific_date.strip(),
            CounsellorAvailability.is_blocked == data.is_blocked,
        )
    ).all()
    for s in existing:
        if not data.is_blocked and not (data.end_time <= s.start_time or data.start_time >= s.end_time):
            raise HTTPException(status_code=409, detail="This time slot overlaps with an existing availability window.")
    slot = CounsellorAvailability(
        counsellor_id=user["sub"],
        day_of_week=data.day_of_week,
        specific_date=data.specific_date.strip(),
        start_time=data.start_time.strip(),
        end_time=data.end_time.strip(),
        is_blocked=data.is_blocked,
    )
    db.add(slot)
    db.commit()
    db.refresh(slot)
    return {
        "slot": {
            "id": slot.id,
            "day_of_week": slot.day_of_week,
            "specific_date": slot.specific_date,
            "start_time": slot.start_time,
            "end_time": slot.end_time,
            "is_blocked": slot.is_blocked,
        }
    }


@router.put("/api/counsellor/availability/{slot_id}")
def update_counsellor_availability(
    slot_id: str,
    data: AvailabilityCreateRequest,
    user: dict = Depends(require_role("counsellor")),
    db: Session = Depends(get_db),
):
    slot = db.get(CounsellorAvailability, slot_id)
    if slot is None or slot.counsellor_id != user["sub"]:
        raise HTTPException(status_code=404, detail="Availability slot not found.")
    if data.start_time >= data.end_time and not data.is_blocked:
        raise HTTPException(status_code=422, detail="End time must be after start time.")
    existing = db.scalars(
        select(CounsellorAvailability).where(
            CounsellorAvailability.id != slot.id,
            CounsellorAvailability.counsellor_id == user["sub"],
            CounsellorAvailability.day_of_week == data.day_of_week,
            CounsellorAvailability.specific_date == data.specific_date.strip(),
            CounsellorAvailability.is_blocked == data.is_blocked,
        )
    ).all()
    for s in existing:
        if not data.is_blocked and not (data.end_time <= s.start_time or data.start_time >= s.end_time):
            raise HTTPException(status_code=409, detail="This time slot overlaps with an existing availability window.")
    slot.day_of_week = data.day_of_week
    slot.specific_date = data.specific_date.strip()
    slot.start_time = data.start_time.strip()
    slot.end_time = data.end_time.strip()
    slot.is_blocked = data.is_blocked
    db.commit()
    return {
        "slot": {
            "id": slot.id,
            "day_of_week": slot.day_of_week,
            "specific_date": slot.specific_date,
            "start_time": slot.start_time,
            "end_time": slot.end_time,
            "is_blocked": slot.is_blocked,
        }
    }


@router.delete("/api/counsellor/availability/{slot_id}")
def delete_counsellor_availability(
    slot_id: str,
    user: dict = Depends(require_role("counsellor")),
    db: Session = Depends(get_db),
):
    slot = db.get(CounsellorAvailability, slot_id)
    if slot is None or slot.counsellor_id != user["sub"]:
        raise HTTPException(status_code=404, detail="Availability slot not found.")
    db.delete(slot)
    db.commit()
    return {"deleted": True}


@router.get("/api/counsellor/checkins")
def counsellor_shared_checkins(user: dict = Depends(require_role("counsellor")), db: Session = Depends(get_db)):
    authorized = _authorized_student_ids(db, user["sub"])
    consented_ids = [
        sid for sid in authorized if _student_consent_map(db, sid).get("share_checkins_with_counsellor", False)
    ]
    if not consented_ids:
        return {"checkins": []}
    users = {u.id: u for u in db.scalars(select(User).where(User.id.in_(consented_ids))).all()}
    rows = db.scalars(
        select(MoodCheckin).where(MoodCheckin.student_id.in_(consented_ids)).order_by(desc(MoodCheckin.created_at)).limit(40)
    ).all()
    return {
        "checkins": [
            {
                "id": c.id,
                "student_id": c.student_id,
                "student_name": users[c.student_id].name if c.student_id in users else "Student",
                "checkin_date": c.checkin_date,
                "mood": c.mood_label,
                "support_level": c.support_level,
                "well_being_score": c.well_being_score,
                "academic_pressure": c.academic_pressure,
                "sleep_quality": c.sleep_quality,
            }
            for c in rows
        ]
    }


@router.get("/api/counsellor/followups")
def list_counsellor_followups(user: dict = Depends(require_role("counsellor")), db: Session = Depends(get_db)):
    rows = db.scalars(
        select(FollowUp).where(FollowUp.counsellor_id == user["sub"]).order_by(desc(FollowUp.created_at))
    ).all()
    users = {u.id: u for u in db.scalars(select(User).where(User.role == "student")).all()}
    return {
        "followups": [
            {
                "id": f.id,
                "student_id": f.student_id,
                "student_name": users[f.student_id].name if f.student_id in users else "Student",
                "due_date": f.due_date,
                "frequency": f.frequency,
                "prompt_message": f.prompt_message,
                "status": f.status,
                "counsellor_notes": f.counsellor_notes,
            }
            for f in rows
        ]
    }


@router.post("/api/counsellor/followups", status_code=201)
def create_counsellor_followup(
    data: CounsellorFollowUpRequest,
    user: dict = Depends(require_role("counsellor")),
    db: Session = Depends(get_db),
):
    if data.student_id not in _authorized_student_ids(db, user["sub"]):
        raise HTTPException(status_code=403, detail="Not authorized for this student.")
    f = FollowUp(
        student_id=data.student_id,
        counsellor_id=user["sub"],
        source="counsellor",
        due_date=data.due_date,
        frequency=data.frequency,
        prompt_message=data.prompt_message.strip(),
        counsellor_notes=data.counsellor_notes.strip(),
    )
    db.add(f)
    db.flush()
    create_notification(
        db,
        user_id=data.student_id,
        category="followup",
        title="New optional follow-up scheduled",
        message=f"{user['name']} scheduled a gentle follow-up check-in for {data.due_date}.",
        link="/progress",
    )
    db.commit()
    return {"id": f.id, "status": f.status, "due_date": f.due_date}


@router.patch("/api/counsellor/followups/{followup_id}")
def update_counsellor_followup(
    followup_id: str,
    data: CounsellorFollowUpUpdateRequest,
    user: dict = Depends(require_role("counsellor")),
    db: Session = Depends(get_db),
):
    f = db.get(FollowUp, followup_id)
    if f is None or f.counsellor_id != user["sub"]:
        raise HTTPException(status_code=404, detail="Follow-up not found.")
    if data.status is not None:
        f.status = data.status
        if data.status == "completed":
            f.completed_at = datetime.now(timezone.utc)
    if data.due_date is not None:
        f.due_date = data.due_date
    if data.frequency is not None:
        f.frequency = data.frequency
    if data.prompt_message is not None:
        f.prompt_message = data.prompt_message.strip()
    if data.counsellor_notes is not None:
        f.counsellor_notes = data.counsellor_notes.strip()
    db.commit()
    return {"id": f.id, "status": f.status, "due_date": f.due_date}


@router.get("/api/counsellor/notes")
def list_counselling_notes(
    student_id: Optional[str] = None,
    user: dict = Depends(require_role("counsellor")),
    db: Session = Depends(get_db),
):
    stmt = select(CounsellingNote).where(CounsellingNote.counsellor_id == user["sub"])
    if student_id:
        stmt = stmt.where(CounsellingNote.student_id == student_id)
    rows = db.scalars(stmt.order_by(desc(CounsellingNote.updated_at))).all()
    users = {u.id: u for u in db.scalars(select(User).where(User.role == "student")).all()}
    return {
        "notes": [
            {
                "id": n.id,
                "student_id": n.student_id,
                "student_name": users[n.student_id].name if n.student_id in users else "Student",
                "appointment_id": n.appointment_id,
                "title": n.title,
                "content": n.content,
                "tags": json.loads(n.tags_json or "[]"),
                "created_at": n.created_at.isoformat(),
                "updated_at": n.updated_at.isoformat(),
            }
            for n in rows
        ]
    }


@router.post("/api/counsellor/notes", status_code=201)
def create_counselling_note(
    data: CounsellingNoteCreateRequest,
    user: dict = Depends(require_role("counsellor")),
    db: Session = Depends(get_db),
):
    if data.student_id not in _authorized_student_ids(db, user["sub"]):
        raise HTTPException(status_code=403, detail="Not authorized to store notes for this student.")
    note = CounsellingNote(
        student_id=data.student_id,
        counsellor_id=user["sub"],
        appointment_id=data.appointment_id,
        title=data.title.strip(),
        content=data.content.strip(),
        tags_json=json.dumps(data.tags),
    )
    db.add(note)
    log_activity(db, user_id=user["sub"], actor_role="counsellor", action="counselling_note_created", target_type="student", target_id=data.student_id)
    db.commit()
    db.refresh(note)
    return {"id": note.id, "title": note.title, "updated_at": note.updated_at.isoformat()}


@router.put("/api/counsellor/notes/{note_id}")
def update_counselling_note(
    note_id: str,
    data: CounsellingNoteUpdateRequest,
    user: dict = Depends(require_role("counsellor")),
    db: Session = Depends(get_db),
):
    note = db.get(CounsellingNote, note_id)
    if note is None or note.counsellor_id != user["sub"]:
        raise HTTPException(status_code=404, detail="Confidential note not found.")
    if data.title is not None:
        note.title = data.title.strip()
    if data.content is not None:
        note.content = data.content.strip()
    if data.tags is not None:
        note.tags_json = json.dumps(data.tags)
    db.commit()
    db.refresh(note)
    return {"id": note.id, "title": note.title, "updated_at": note.updated_at.isoformat()}


@router.delete("/api/counsellor/notes/{note_id}")
def delete_counselling_note(
    note_id: str,
    user: dict = Depends(require_role("counsellor")),
    db: Session = Depends(get_db),
):
    note = db.get(CounsellingNote, note_id)
    if note is None or note.counsellor_id != user["sub"]:
        raise HTTPException(status_code=404, detail="Confidential note not found.")
    db.delete(note)
    db.commit()
    return {"deleted": True}


@router.get("/api/counsellor/support-plans")
def list_counsellor_support_plans(user: dict = Depends(require_role("counsellor")), db: Session = Depends(get_db)):
    plans = db.scalars(
        select(SupportPlan).where(SupportPlan.counsellor_id == user["sub"]).order_by(desc(SupportPlan.created_at))
    ).all()
    users = {u.id: u for u in db.scalars(select(User).where(User.role == "student")).all()}
    return {
        "support_plans": [
            {
                "id": p.id,
                "student_id": p.student_id,
                "student_name": users[p.student_id].name if p.student_id in users else "Student",
                "title": p.title,
                "student_visible_summary": p.student_visible_summary,
                "suggested_activities": json.loads(p.suggested_activities_json or "[]"),
                "goals": json.loads(p.goals_json or "[]"),
                "academic_referrals": p.academic_referrals,
                "peer_recommendations": p.peer_recommendations,
                "checkin_cadence": p.checkin_cadence,
                "outcome_notes": p.outcome_notes,
                "counsellor_private_notes": p.counsellor_private_notes,
                "status": p.status,
                "created_at": p.created_at.isoformat(),
            }
            for p in plans
        ]
    }


@router.post("/api/counsellor/support-plans", status_code=201)
def create_support_plan(
    data: SupportPlanCreateRequest,
    user: dict = Depends(require_role("counsellor")),
    db: Session = Depends(get_db),
):
    if data.student_id not in _authorized_student_ids(db, user["sub"]):
        raise HTTPException(status_code=403, detail="Not authorized to create a plan for this student.")
    plan = SupportPlan(
        student_id=data.student_id,
        counsellor_id=user["sub"],
        title=data.title.strip(),
        student_visible_summary=data.student_visible_summary.strip(),
        suggested_activities_json=json.dumps(data.suggested_activities),
        goals_json=json.dumps(data.goals),
        academic_referrals=data.academic_referrals.strip(),
        peer_recommendations=data.peer_recommendations.strip(),
        checkin_cadence=data.checkin_cadence.strip(),
        outcome_notes=data.outcome_notes.strip(),
        counsellor_private_notes=data.counsellor_private_notes.strip(),
    )
    db.add(plan)
    db.flush()
    create_notification(
        db,
        user_id=data.student_id,
        category="support_plan",
        title="Personalized support plan updated",
        message=f"{user['name']} shared a support plan: {plan.title}.",
        link="/support",
    )
    record_journey_step(
        db,
        student_id=data.student_id,
        step_key="support",
        title=f"Support plan shared: {plan.title}",
        detail=plan.student_visible_summary[:160],
        reference_type="support_plan",
        reference_id=plan.id,
    )
    db.commit()
    return {"id": plan.id, "title": plan.title, "status": plan.status}


@router.patch("/api/counsellor/support-plans/{plan_id}")
@router.put("/api/counsellor/support-plans/{plan_id}")
def update_support_plan(
    plan_id: str,
    data: SupportPlanUpdateRequest,
    user: dict = Depends(require_role("counsellor")),
    db: Session = Depends(get_db),
):
    plan = db.get(SupportPlan, plan_id)
    if plan is None or plan.counsellor_id != user["sub"]:
        raise HTTPException(status_code=404, detail="Support plan not found.")
    if data.title is not None:
        plan.title = data.title.strip()
    if data.student_visible_summary is not None:
        plan.student_visible_summary = data.student_visible_summary.strip()
    if data.suggested_activities is not None:
        plan.suggested_activities_json = json.dumps(data.suggested_activities)
    if data.goals is not None:
        plan.goals_json = json.dumps(data.goals)
    if data.academic_referrals is not None:
        plan.academic_referrals = data.academic_referrals.strip()
    if data.peer_recommendations is not None:
        plan.peer_recommendations = data.peer_recommendations.strip()
    if data.checkin_cadence is not None:
        plan.checkin_cadence = data.checkin_cadence.strip()
    if data.outcome_notes is not None:
        plan.outcome_notes = data.outcome_notes.strip()
    if data.counsellor_private_notes is not None:
        plan.counsellor_private_notes = data.counsellor_private_notes.strip()
    if data.status in {"active", "completed", "paused"}:
        plan.status = data.status

    record_journey_step(
        db,
        student_id=plan.student_id,
        step_key="track",
        title=f"Support plan updated: {plan.title}",
        detail=f"Status: {plan.status}",
        reference_type="support_plan",
        reference_id=plan.id,
    )
    create_notification(
        db,
        user_id=plan.student_id,
        category="support_plan",
        title="Support plan progress updated",
        message=f"{user['name']} updated your support plan '{plan.title}'.",
        link="/support",
    )
    db.commit()
    return {"id": plan.id, "status": plan.status, "title": plan.title}
