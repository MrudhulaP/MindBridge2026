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
from app.models.wellbeing import MoodCheckin, StudentReflection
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
    status: str  # pending | completed | disabled
    counsellor_notes: Optional[str] = Field(default=None, max_length=2000)


class SupportPlanCreateRequest(BaseModel):
    student_id: str
    title: str = Field(min_length=2, max_length=160)
    student_visible_summary: str = Field(default="", max_length=3000)
    suggested_activities: List[str] = Field(default_factory=list)
    academic_referrals: str = Field(default="", max_length=1000)
    peer_recommendations: str = Field(default="", max_length=1000)
    checkin_cadence: str = Field(default="Weekly", max_length=48)
    counsellor_private_notes: str = Field(default="", max_length=4000)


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
def list_appointments(user: dict = Depends(current_user), db: Session = Depends(get_db)):
    role = user.get("role")
    if role == "admin":
        rows = db.scalars(select(Appointment).order_by(desc(Appointment.created_at))).all()
        users = {u.id: u for u in db.scalars(select(User)).all()}
        return {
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
                    "status": a.status,
                    "created_at": a.created_at.isoformat(),
                }
                for a in rows
            ]
        }
    if role == "student":
        rows = db.scalars(
            select(Appointment).where(Appointment.student_id == user["sub"]).order_by(desc(Appointment.created_at))
        ).all()
        return {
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
        rows = db.scalars(
            select(Appointment)
            .where(or_(Appointment.counsellor_user_id == user["sub"], Appointment.counsellor_user_id.is_(None)))
            .order_by(desc(Appointment.created_at))
        ).all()
        users = {u.id: u for u in db.scalars(select(User)).all()}
        return {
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
    }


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
        appt.suggested_date = data.suggested_date
        appt.suggested_time = data.suggested_time
        appt.status = "RESCHEDULE_REQUESTED"
        notif_title = "New appointment time suggested"
        notif_msg = f"{user['name']} suggested moving your session to {data.suggested_date} ({data.suggested_time})."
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
    f.status = data.status
    if data.status == "completed":
        f.completed_at = datetime.now(timezone.utc)
    if data.counsellor_notes is not None:
        f.counsellor_notes = data.counsellor_notes.strip()
    db.commit()
    return {"id": f.id, "status": f.status}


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
                "academic_referrals": p.academic_referrals,
                "peer_recommendations": p.peer_recommendations,
                "checkin_cadence": p.checkin_cadence,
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
        academic_referrals=data.academic_referrals.strip(),
        peer_recommendations=data.peer_recommendations.strip(),
        checkin_cadence=data.checkin_cadence.strip(),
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
