import csv
import io
import json
import os
import uuid
from datetime import date
from typing import List, Optional

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field
from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from app.auth import current_user, require_role
from app.core.config import settings
from app.database import get_db
from app.models.campus import (
    Club,
    ClubAnnouncement,
    ClubMembership,
    Event,
    EventRegistration,
    GroupPost,
    GroupReport,
    PeerGroupMembership,
    PeerSupportGroup,
)
from app.models.users import User
from app.services.audit import log_activity
from app.services.notifications import create_notification
from app.services.recommendations import record_journey_step

router = APIRouter(tags=["Campus Connect, Clubs & Peer Circles"])


class ClubUpdateRequest(BaseModel):
    name: Optional[str] = Field(default=None, max_length=140)
    category: Optional[str] = Field(default=None, max_length=80)
    department: Optional[str] = Field(default=None, max_length=120)
    description: Optional[str] = Field(default=None, max_length=2000)
    meeting_schedule: Optional[str] = Field(default=None, max_length=160)
    contact_email: Optional[str] = Field(default=None, max_length=254)
    logo_url: Optional[str] = Field(default=None, max_length=500)


class EventCreateRequest(BaseModel):
    title: str = Field(min_length=2, max_length=160)
    category: str = Field(min_length=2, max_length=80)
    description: str = Field(default="", max_length=2000)
    event_date: str
    event_time: str = Field(default="4:00 PM", max_length=32)
    venue: str = Field(min_length=2, max_length=160)
    capacity: int = Field(default=100, ge=1, le=5000)
    registration_deadline: str = Field(default="", max_length=10)
    banner_url: str = Field(default="", max_length=500)
    interest_tags: List[str] = Field(default_factory=list)
    target_departments: List[str] = Field(default_factory=list)


class EventUpdateRequest(BaseModel):
    title: Optional[str] = Field(default=None, max_length=160)
    category: Optional[str] = Field(default=None, max_length=80)
    description: Optional[str] = Field(default=None, max_length=2000)
    event_date: Optional[str] = None
    event_time: Optional[str] = None
    venue: Optional[str] = None
    capacity: Optional[int] = Field(default=None, ge=1, le=5000)
    registration_deadline: Optional[str] = None
    banner_url: Optional[str] = None
    interest_tags: Optional[List[str]] = None
    target_departments: Optional[List[str]] = None
    status: Optional[str] = None  # published | hidden | cancelled


class RegistrationStatusRequest(BaseModel):
    status: str  # registered | attended | cancelled


class AnnouncementCreateRequest(BaseModel):
    title: str = Field(min_length=2, max_length=160)
    message: str = Field(min_length=2, max_length=2000)
    audience: str = Field(default="club_members")  # club_members | event_participants
    event_id: Optional[str] = None


class MembershipDecisionRequest(BaseModel):
    status: str  # approved | rejected | removed


class GroupPostCreateRequest(BaseModel):
    content: str = Field(min_length=2, max_length=2000)
    is_announcement: bool = False


class GroupReportCreateRequest(BaseModel):
    reason: str = Field(min_length=3, max_length=500)


class GroupModerationRequest(BaseModel):
    action: str  # approve_member | reject_member | remove_post | resolve_report
    target_id: str


def _get_coordinator_club(db: Session, coordinator_id: str) -> Club:
    club = db.scalar(select(Club).where(Club.coordinator_id == coordinator_id))
    if club is None:
        raise HTTPException(status_code=404, detail="No club is linked to your coordinator account.")
    return club


# ---------------------------------------------------------------------------
# Student & Shared Campus Connect Endpoints
# ---------------------------------------------------------------------------

@router.get("/api/clubs")
def list_clubs(
    category: Optional[str] = None,
    q: Optional[str] = None,
    user: dict = Depends(current_user),
    db: Session = Depends(get_db),
):
    stmt = select(Club).where(Club.status == "approved")
    if category and category != "All":
        stmt = stmt.where(Club.category == category)
    clubs = db.scalars(stmt.order_by(Club.name)).all()

    memberships = {}
    if user["role"] == "student":
        for m in db.scalars(select(ClubMembership).where(ClubMembership.student_id == user["sub"])).all():
            memberships[m.club_id] = m.status

    counts = {}
    for m in db.scalars(select(ClubMembership).where(ClubMembership.status == "approved")).all():
        counts[m.club_id] = counts.get(m.club_id, 0) + 1

    q_lower = (q or "").strip().lower()
    items = []
    for c in clubs:
        if q_lower and q_lower not in c.name.lower() and q_lower not in c.description.lower() and q_lower not in c.category.lower():
            continue
        items.append(
            {
                "id": c.id,
                "name": c.name,
                "category": c.category,
                "department": c.department,
                "description": c.description,
                "meeting_schedule": c.meeting_schedule,
                "contact_email": c.contact_email,
                "logo_url": c.logo_url,
                "member_count": counts.get(c.id, 0),
                "membership_status": memberships.get(c.id),
            }
        )
    return {"clubs": items}


@router.post("/api/clubs/{club_id}/join")
def join_club(club_id: str, user: dict = Depends(require_role("student")), db: Session = Depends(get_db)):
    club = db.get(Club, club_id)
    if club is None or club.status != "approved":
        raise HTTPException(status_code=404, detail="Club not found.")

    existing = db.scalar(
        select(ClubMembership).where(ClubMembership.club_id == club_id, ClubMembership.student_id == user["sub"])
    )
    if existing and existing.status in {"pending", "approved"}:
        return {"status": existing.status, "message": f"Membership is already {existing.status}."}

    if existing:
        existing.status = "pending"
    else:
        db.add(ClubMembership(club_id=club_id, student_id=user["sub"], status="pending"))

    if club.coordinator_id:
        create_notification(
            db,
            user_id=club.coordinator_id,
            category="club",
            title="New club membership request",
            message=f"{user['name']} requested to join {club.name}.",
            link="/coordinator/members",
        )
    db.commit()
    return {"status": "pending", "message": f"Membership request sent to {club.name}."}


@router.get("/api/events")
def list_events(
    category: Optional[str] = None,
    q: Optional[str] = None,
    user: dict = Depends(current_user),
    db: Session = Depends(get_db),
):
    clubs = {c.id: c for c in db.scalars(select(Club).where(Club.status == "approved")).all()}
    stmt = select(Event).where(Event.status == "published")
    if category and category != "All":
        stmt = stmt.where(Event.category == category)
    events = db.scalars(stmt.order_by(Event.event_date)).all()

    reg_counts: dict[str, int] = {}
    my_regs: set[str] = set()
    for r in db.scalars(select(EventRegistration).where(EventRegistration.status.in_(["registered", "attended"]))).all():
        reg_counts[r.event_id] = reg_counts.get(r.event_id, 0) + 1
        if r.student_id == user["sub"]:
            my_regs.add(r.event_id)

    q_lower = (q or "").strip().lower()
    items = []
    for ev in events:
        club = clubs.get(ev.club_id)
        if club is None:
            continue
        if q_lower and q_lower not in ev.title.lower() and q_lower not in ev.description.lower():
            continue
        registered_count = reg_counts.get(ev.id, 0)
        items.append(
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
                "spots_remaining": max(0, ev.capacity - registered_count),
                "registered_count": registered_count,
                "registration_deadline": ev.registration_deadline,
                "banner_url": ev.banner_url,
                "is_registered": ev.id in my_regs,
            }
        )
    return {"events": items}


@router.post("/api/events/{event_id}/register")
def register_for_event(event_id: str, user: dict = Depends(require_role("student")), db: Session = Depends(get_db)):
    ev = db.get(Event, event_id)
    if ev is None or ev.status != "published":
        raise HTTPException(status_code=404, detail="Event not available.")

    active_regs = db.scalars(
        select(EventRegistration).where(EventRegistration.event_id == event_id, EventRegistration.status.in_(["registered", "attended"]))
    ).all()
    if any(r.student_id == user["sub"] for r in active_regs):
        return {"status": "registered", "message": "You are already registered for this event."}
    if len(active_regs) >= ev.capacity:
        raise HTTPException(status_code=409, detail="This event has reached capacity.")

    existing = db.scalar(
        select(EventRegistration).where(EventRegistration.event_id == event_id, EventRegistration.student_id == user["sub"])
    )
    if existing:
        existing.status = "registered"
    else:
        db.add(EventRegistration(event_id=event_id, student_id=user["sub"], status="registered"))

    club = db.get(Club, ev.club_id)
    create_notification(
        db,
        user_id=user["sub"],
        category="event",
        title="Event registration confirmed",
        message=f"You are registered for {ev.title} on {ev.event_date} at {ev.venue}.",
        link="/campus-connect",
    )
    if club and club.coordinator_id:
        create_notification(
            db,
            user_id=club.coordinator_id,
            category="event",
            title="New event registration",
            message=f"{user['name']} registered for {ev.title}.",
            link="/coordinator/registrations",
        )
    record_journey_step(
        db,
        student_id=user["sub"],
        step_key="connect",
        title=f"Registered for campus event: {ev.title}",
        detail=f"{ev.event_date} · {ev.venue}",
        reference_type="event",
        reference_id=ev.id,
    )
    db.commit()
    return {"status": "registered", "event_id": ev.id, "message": f"Registered for {ev.title}."}


@router.post("/api/events/{event_id}/cancel")
def cancel_event_registration(event_id: str, user: dict = Depends(require_role("student")), db: Session = Depends(get_db)):
    reg = db.scalar(
        select(EventRegistration).where(EventRegistration.event_id == event_id, EventRegistration.student_id == user["sub"])
    )
    if reg is None or reg.status == "cancelled":
        raise HTTPException(status_code=404, detail="Active registration not found.")
    reg.status = "cancelled"
    db.commit()
    return {"status": "cancelled", "event_id": event_id}


@router.get("/api/student/campus/registrations")
def my_campus_registrations(user: dict = Depends(require_role("student")), db: Session = Depends(get_db)):
    regs = db.scalars(
        select(EventRegistration).where(EventRegistration.student_id == user["sub"]).order_by(desc(EventRegistration.registered_at))
    ).all()
    events = {e.id: e for e in db.scalars(select(Event)).all()}
    clubs = {c.id: c for c in db.scalars(select(Club)).all()}
    return {
        "registrations": [
            {
                "id": r.id,
                "event_id": r.event_id,
                "status": r.status,
                "registered_at": r.registered_at.isoformat(),
                "event_title": events[r.event_id].title if r.event_id in events else "Event",
                "event_date": events[r.event_id].event_date if r.event_id in events else "",
                "event_time": events[r.event_id].event_time if r.event_id in events else "",
                "venue": events[r.event_id].venue if r.event_id in events else "",
                "club_name": clubs[events[r.event_id].club_id].name if (r.event_id in events and events[r.event_id].club_id in clubs) else "",
            }
            for r in regs
        ]
    }


# ---------------------------------------------------------------------------
# Moderated Peer-Support Circles
# ---------------------------------------------------------------------------

@router.get("/api/peer-groups")
def list_peer_groups(user: dict = Depends(current_user), db: Session = Depends(get_db)):
    groups = db.scalars(select(PeerSupportGroup).where(PeerSupportGroup.is_active.is_(True))).all()
    my_memberships = {}
    if user["role"] == "student":
        for m in db.scalars(select(PeerGroupMembership).where(PeerGroupMembership.student_id == user["sub"])).all():
            my_memberships[m.group_id] = m.status
    member_counts: dict[str, int] = {}
    for m in db.scalars(select(PeerGroupMembership).where(PeerGroupMembership.status == "approved")).all():
        member_counts[m.group_id] = member_counts.get(m.group_id, 0) + 1

    return {
        "groups": [
            {
                "id": g.id,
                "name": g.name,
                "topic": g.topic,
                "description": g.description,
                "guidelines": g.guidelines,
                "member_count": member_counts.get(g.id, 0),
                "membership_status": my_memberships.get(g.id),
            }
            for g in groups
        ]
    }


@router.post("/api/peer-groups/{group_id}/join")
def join_peer_group(group_id: str, user: dict = Depends(require_role("student")), db: Session = Depends(get_db)):
    group = db.get(PeerSupportGroup, group_id)
    if group is None or not group.is_active:
        raise HTTPException(status_code=404, detail="Peer-support group not found.")
    existing = db.scalar(
        select(PeerGroupMembership).where(PeerGroupMembership.group_id == group_id, PeerGroupMembership.student_id == user["sub"])
    )
    if existing and existing.status in {"pending", "approved"}:
        return {"status": existing.status}
    if existing:
        existing.status = "pending"
    else:
        db.add(PeerGroupMembership(group_id=group_id, student_id=user["sub"], status="pending"))

    if group.moderator_id:
        create_notification(
            db,
            user_id=group.moderator_id,
            category="peer_group",
            title="Peer circle membership request",
            message=f"{user['name']} requested to join {group.name}.",
            link="/counsellor",
        )
    db.commit()
    return {"status": "pending", "message": f"Membership request submitted for {group.name}."}


@router.post("/api/peer-groups/{group_id}/leave")
def leave_peer_group(group_id: str, user: dict = Depends(require_role("student")), db: Session = Depends(get_db)):
    membership = db.scalar(
        select(PeerGroupMembership).where(PeerGroupMembership.group_id == group_id, PeerGroupMembership.student_id == user["sub"])
    )
    if membership is None:
        raise HTTPException(status_code=404, detail="Membership not found.")
    membership.status = "left"
    db.commit()
    return {"status": "left"}


@router.get("/api/peer-groups/{group_id}/posts")
def list_peer_group_posts(group_id: str, user: dict = Depends(current_user), db: Session = Depends(get_db)):
    group = db.get(PeerSupportGroup, group_id)
    if group is None:
        raise HTTPException(status_code=404, detail="Group not found.")

    if user["role"] == "student":
        membership = db.scalar(
            select(PeerGroupMembership).where(
                PeerGroupMembership.group_id == group_id,
                PeerGroupMembership.student_id == user["sub"],
                PeerGroupMembership.status == "approved",
            )
        )
        if membership is None:
            raise HTTPException(status_code=403, detail="Join and get approved in this peer circle to view discussions.")

    posts = db.scalars(
        select(GroupPost)
        .where(GroupPost.group_id == group_id, GroupPost.status == "visible")
        .order_by(desc(GroupPost.created_at))
        .limit(50)
    ).all()
    users = {u.id: u for u in db.scalars(select(User)).all()}
    return {
        "posts": [
            {
                "id": p.id,
                "author_name": users[p.author_id].name if p.author_id in users else "Member",
                "author_role": users[p.author_id].role if p.author_id in users else "student",
                "is_announcement": p.is_announcement,
                "content": p.content,
                "created_at": p.created_at.isoformat(),
            }
            for p in posts
        ]
    }


@router.post("/api/peer-groups/{group_id}/posts", status_code=201)
def create_peer_group_post(
    group_id: str,
    data: GroupPostCreateRequest,
    user: dict = Depends(require_role("student", "counsellor", "admin")),
    db: Session = Depends(get_db),
):
    group = db.get(PeerSupportGroup, group_id)
    if group is None:
        raise HTTPException(status_code=404, detail="Group not found.")

    if user["role"] == "student":
        membership = db.scalar(
            select(PeerGroupMembership).where(
                PeerGroupMembership.group_id == group_id,
                PeerGroupMembership.student_id == user["sub"],
                PeerGroupMembership.status == "approved",
            )
        )
        if membership is None:
            raise HTTPException(status_code=403, detail="Only approved members can post in this group.")

    post = GroupPost(
        group_id=group_id,
        author_id=user["sub"],
        is_announcement=data.is_announcement and user["role"] in {"counsellor", "admin"},
        content=data.content.strip(),
    )
    db.add(post)
    db.commit()
    db.refresh(post)
    return {"id": post.id, "content": post.content, "created_at": post.created_at.isoformat()}


@router.post("/api/peer-groups/posts/{post_id}/report", status_code=201)
def report_group_post(
    post_id: str,
    data: GroupReportCreateRequest,
    user: dict = Depends(require_role("student")),
    db: Session = Depends(get_db),
):
    post = db.get(GroupPost, post_id)
    if post is None:
        raise HTTPException(status_code=404, detail="Post not found.")
    report = GroupReport(post_id=post_id, reporter_id=user["sub"], reason=data.reason.strip())
    db.add(report)
    group = db.get(PeerSupportGroup, post.group_id)
    if group and group.moderator_id:
        create_notification(
            db,
            user_id=group.moderator_id,
            category="moderation",
            title="Peer-circle post reported",
            message=f"A post in {group.name} was flagged for moderator review.",
            link="/counsellor",
        )
    db.commit()
    return {"reported": True, "report_id": report.id}


@router.get("/api/peer-groups/moderation/queue")
def peer_moderation_queue(
    user: dict = Depends(require_role("counsellor", "admin")),
    db: Session = Depends(get_db),
):
    pending_members = db.scalars(
        select(PeerGroupMembership).where(PeerGroupMembership.status == "pending")
    ).all()
    open_reports = db.scalars(select(GroupReport).where(GroupReport.status == "open")).all()
    groups = {g.id: g for g in db.scalars(select(PeerSupportGroup)).all()}
    users = {u.id: u for u in db.scalars(select(User)).all()}
    posts = {p.id: p for p in db.scalars(select(GroupPost)).all()}

    return {
        "pending_memberships": [
            {
                "id": m.id,
                "group_id": m.group_id,
                "group_name": groups[m.group_id].name if m.group_id in groups else "Circle",
                "student_name": users[m.student_id].name if m.student_id in users else "Student",
                "joined_at": m.joined_at.isoformat(),
            }
            for m in pending_members
        ],
        "open_reports": [
            {
                "id": r.id,
                "post_id": r.post_id,
                "post_content": posts[r.post_id].content if r.post_id in posts else "",
                "reason": r.reason,
                "created_at": r.created_at.isoformat(),
            }
            for r in open_reports
        ],
    }


@router.post("/api/peer-groups/moderation/act")
def moderate_peer_group(
    data: GroupModerationRequest,
    user: dict = Depends(require_role("counsellor", "admin")),
    db: Session = Depends(get_db),
):
    if data.action in {"approve_member", "reject_member"}:
        m = db.get(PeerGroupMembership, data.target_id)
        if m is None:
            raise HTTPException(status_code=404, detail="Membership request not found.")
        m.status = "approved" if data.action == "approve_member" else "rejected"
        group = db.get(PeerSupportGroup, m.group_id)
        create_notification(
            db,
            user_id=m.student_id,
            category="peer_group",
            title="Peer-support circle update",
            message=f"Your request to join {group.name if group else 'the peer circle'} was {m.status}.",
            link="/campus-connect",
        )
    elif data.action == "remove_post":
        p = db.get(GroupPost, data.target_id)
        if p is None:
            raise HTTPException(status_code=404, detail="Post not found.")
        p.status = "removed"
    elif data.action == "resolve_report":
        r = db.get(GroupReport, data.target_id)
        if r is None:
            raise HTTPException(status_code=404, detail="Report not found.")
        r.status = "resolved"
    else:
        raise HTTPException(status_code=422, detail="Unsupported moderation action.")

    db.commit()
    return {"ok": True}


# ---------------------------------------------------------------------------
# Club Coordinator Portal Endpoints (Strictly Isolated from Mental Health Data)
# ---------------------------------------------------------------------------

@router.get("/api/coordinator/dashboard")
def coordinator_dashboard(user: dict = Depends(require_role("coordinator")), db: Session = Depends(get_db)):
    club = _get_coordinator_club(db, user["sub"])
    members = db.scalars(select(ClubMembership).where(ClubMembership.club_id == club.id)).all()
    events = db.scalars(select(Event).where(Event.club_id == club.id).order_by(desc(Event.event_date))).all()
    event_ids = [e.id for e in events]
    regs = (
        db.scalars(select(EventRegistration).where(EventRegistration.event_id.in_(event_ids), EventRegistration.status == "registered")).all()
        if event_ids
        else []
    )
    announcements = db.scalars(select(ClubAnnouncement).where(ClubAnnouncement.club_id == club.id)).all()

    return {
        "club": {
            "id": club.id,
            "name": club.name,
            "category": club.category,
            "status": club.status,
        },
        "stats": {
            "approved_members": sum(1 for m in members if m.status == "approved"),
            "pending_members": sum(1 for m in members if m.status == "pending"),
            "published_events": sum(1 for e in events if e.status == "published"),
            "total_registrations": len(regs),
            "announcements_sent": len(announcements),
        },
        "recent_events": [
            {
                "id": e.id,
                "title": e.title,
                "event_date": e.event_date,
                "event_time": e.event_time,
                "venue": e.venue,
                "status": e.status,
            }
            for e in events[:5]
        ],
    }


@router.get("/api/coordinator/club")
def get_my_club(user: dict = Depends(require_role("coordinator")), db: Session = Depends(get_db)):
    club = _get_coordinator_club(db, user["sub"])
    return {
        "club": {
            "id": club.id,
            "name": club.name,
            "category": club.category,
            "department": club.department,
            "description": club.description,
            "meeting_schedule": club.meeting_schedule,
            "contact_email": club.contact_email,
            "logo_url": club.logo_url,
            "status": club.status,
        }
    }


@router.put("/api/coordinator/club")
def update_my_club(
    data: ClubUpdateRequest,
    user: dict = Depends(require_role("coordinator")),
    db: Session = Depends(get_db),
):
    club = _get_coordinator_club(db, user["sub"])
    if data.name is not None:
        new_name = data.name.strip()
        if new_name != club.name:
            existing_club = db.scalar(select(Club).where(Club.name == new_name, Club.id != club.id))
            if existing_club:
                raise HTTPException(status_code=409, detail="Another club already uses that name.")
        club.name = new_name
    if data.category is not None:
        club.category = data.category.strip()
    if data.department is not None:
        club.department = data.department.strip()
    if data.description is not None:
        club.description = data.description.strip()
    if data.meeting_schedule is not None:
        club.meeting_schedule = data.meeting_schedule.strip()
    if data.contact_email is not None:
        club.contact_email = data.contact_email.strip()
    if data.logo_url is not None:
        club.logo_url = data.logo_url.strip()
    db.commit()
    return {"club": {"id": club.id, "name": club.name, "category": club.category, "status": club.status}}


@router.post("/api/coordinator/club/submit")
def submit_club_for_approval(
    user: dict = Depends(require_role("coordinator")),
    db: Session = Depends(get_db),
):
    club = _get_coordinator_club(db, user["sub"])
    if club.status == "approved":
        return {"id": club.id, "status": club.status, "message": "Your club is already approved."}
    club.status = "pending"
    for admin_user in db.scalars(select(User).where(User.role.in_(["admin", "super_admin"]), User.status == "active")).all():
        create_notification(
            db,
            user_id=admin_user.id,
            category="club",
            title="Club submitted for review",
            message=f"{user['name']} submitted '{club.name}' for administrator approval.",
            link="/institution",
        )
    db.commit()
    return {"id": club.id, "status": club.status, "message": "Club submitted for administrator approval."}


@router.get("/api/coordinator/events")
def list_coordinator_events(user: dict = Depends(require_role("coordinator")), db: Session = Depends(get_db)):
    club = _get_coordinator_club(db, user["sub"])
    events = db.scalars(select(Event).where(Event.club_id == club.id).order_by(desc(Event.event_date))).all()
    regs = db.scalars(select(EventRegistration).where(EventRegistration.status.in_(["registered", "attended"]))).all()
    counts: dict[str, int] = {}
    for r in regs:
        counts[r.event_id] = counts.get(r.event_id, 0) + 1
    return {
        "events": [
            {
                "id": e.id,
                "title": e.title,
                "category": e.category,
                "description": e.description,
                "event_date": e.event_date,
                "event_time": e.event_time,
                "venue": e.venue,
                "capacity": e.capacity,
                "registered_count": counts.get(e.id, 0),
                "registration_deadline": e.registration_deadline,
                "banner_url": e.banner_url,
                "interest_tags": json.loads(e.interest_tags_json or "[]"),
                "target_departments": json.loads(e.target_departments_json or "[]"),
                "status": e.status,
            }
            for e in events
        ]
    }


@router.post("/api/coordinator/events", status_code=201)
def create_coordinator_event(
    data: EventCreateRequest,
    user: dict = Depends(require_role("coordinator")),
    db: Session = Depends(get_db),
):
    club = _get_coordinator_club(db, user["sub"])
    if club.status != "approved":
        raise HTTPException(status_code=403, detail="Your club must be approved by an administrator before publishing events.")
    ev = Event(
        club_id=club.id,
        title=data.title.strip(),
        category=data.category.strip(),
        description=data.description.strip(),
        event_date=data.event_date,
        event_time=data.event_time.strip(),
        venue=data.venue.strip(),
        capacity=data.capacity,
        registration_deadline=data.registration_deadline,
        banner_url=data.banner_url.strip(),
        interest_tags_json=json.dumps(data.interest_tags),
        target_departments_json=json.dumps(data.target_departments),
    )
    db.add(ev)
    db.flush()
    log_activity(db, user_id=user["sub"], actor_role="coordinator", action="event_created", target_type="event", target_id=ev.id)
    db.commit()
    return {"id": ev.id, "title": ev.title, "event_date": ev.event_date}


@router.put("/api/coordinator/events/{event_id}")
def update_coordinator_event(
    event_id: str,
    data: EventUpdateRequest,
    user: dict = Depends(require_role("coordinator")),
    db: Session = Depends(get_db),
):
    club = _get_coordinator_club(db, user["sub"])
    ev = db.get(Event, event_id)
    if ev is None or ev.club_id != club.id:
        raise HTTPException(status_code=404, detail="Event not found.")

    for field in ["title", "category", "description", "event_date", "event_time", "venue", "capacity", "registration_deadline", "banner_url", "status"]:
        val = getattr(data, field)
        if val is not None:
            setattr(ev, field, val.strip() if isinstance(val, str) else val)
    if data.interest_tags is not None:
        ev.interest_tags_json = json.dumps(data.interest_tags)
    if data.target_departments is not None:
        ev.target_departments_json = json.dumps(data.target_departments)

    # Notify registered participants of updates/cancellations
    regs = db.scalars(
        select(EventRegistration).where(EventRegistration.event_id == ev.id, EventRegistration.status == "registered")
    ).all()
    for reg in regs:
        create_notification(
            db,
            user_id=reg.student_id,
            category="event",
            title="Event updated" if ev.status != "cancelled" else "Event cancelled",
            message=f"{ev.title} ({ev.event_date} · {ev.venue}) has been {'cancelled' if ev.status == 'cancelled' else 'updated'}.",
            link="/campus-connect",
        )
    db.commit()
    return {"id": ev.id, "status": ev.status, "title": ev.title}


@router.delete("/api/coordinator/events/{event_id}")
def delete_coordinator_event(
    event_id: str,
    user: dict = Depends(require_role("coordinator")),
    db: Session = Depends(get_db),
):
    club = _get_coordinator_club(db, user["sub"])
    ev = db.get(Event, event_id)
    if ev is None or ev.club_id != club.id:
        raise HTTPException(status_code=404, detail="Event not found.")
    db.delete(ev)
    log_activity(db, user_id=user["sub"], actor_role="coordinator", action="event_deleted", target_type="event", target_id=event_id)
    db.commit()
    return {"deleted": True, "id": event_id}


@router.get("/api/coordinator/memberships")
def list_club_memberships(user: dict = Depends(require_role("coordinator")), db: Session = Depends(get_db)):
    club = _get_coordinator_club(db, user["sub"])
    rows = db.scalars(
        select(ClubMembership).where(ClubMembership.club_id == club.id).order_by(desc(ClubMembership.joined_at))
    ).all()
    users = {u.id: u for u in db.scalars(select(User).where(User.role == "student")).all()}
    return {
        "memberships": [
            {
                "id": m.id,
                "student_id": m.student_id,
                "student_name": users[m.student_id].name if m.student_id in users else "Student",
                "student_email": users[m.student_id].email if m.student_id in users else "",
                "department": users[m.student_id].student_profile.department if (m.student_id in users and users[m.student_id].student_profile) else "",
                "status": m.status,
                "joined_at": m.joined_at.isoformat(),
            }
            for m in rows
        ]
    }


@router.patch("/api/coordinator/memberships/{membership_id}")
def decide_club_membership(
    membership_id: str,
    data: MembershipDecisionRequest,
    user: dict = Depends(require_role("coordinator")),
    db: Session = Depends(get_db),
):
    club = _get_coordinator_club(db, user["sub"])
    m = db.get(ClubMembership, membership_id)
    if m is None or m.club_id != club.id:
        raise HTTPException(status_code=404, detail="Membership request not found.")
    if data.status not in {"approved", "rejected", "left"}:
        raise HTTPException(status_code=422, detail="Invalid membership status.")
    m.status = data.status
    create_notification(
        db,
        user_id=m.student_id,
        category="club",
        title="Club membership update",
        message=f"Your membership in {club.name} is now {data.status}.",
        link="/campus-connect",
    )
    db.commit()
    return {"id": m.id, "status": m.status}


@router.get("/api/coordinator/registrations")
def list_event_registrations(
    event_id: Optional[str] = None,
    user: dict = Depends(require_role("coordinator")),
    db: Session = Depends(get_db),
):
    club = _get_coordinator_club(db, user["sub"])
    events = {e.id: e for e in db.scalars(select(Event).where(Event.club_id == club.id)).all()}
    target_ids = [event_id] if (event_id and event_id in events) else list(events.keys())
    if not target_ids:
        return {"registrations": []}
    regs = db.scalars(
        select(EventRegistration).where(EventRegistration.event_id.in_(target_ids)).order_by(desc(EventRegistration.registered_at))
    ).all()
    users = {u.id: u for u in db.scalars(select(User).where(User.role == "student")).all()}
    return {
        "registrations": [
            {
                "id": r.id,
                "event_id": r.event_id,
                "event_title": events[r.event_id].title,
                "student_name": users[r.student_id].name if r.student_id in users else "Student",
                "student_email": users[r.student_id].email if r.student_id in users else "",
                "department": users[r.student_id].student_profile.department if (r.student_id in users and users[r.student_id].student_profile) else "",
                "status": r.status,
                "registered_at": r.registered_at.isoformat(),
            }
            for r in regs
        ]
    }


@router.get("/api/coordinator/registrations/export")
def export_event_registrations_csv(
    event_id: Optional[str] = None,
    user: dict = Depends(require_role("coordinator")),
    db: Session = Depends(get_db),
):
    payload = list_event_registrations(event_id=event_id, user=user, db=db)
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(["Event", "Student Name", "Student Email", "Department", "Status", "Registered At"])
    for row in payload["registrations"]:
        writer.writerow([row["event_title"], row["student_name"], row["student_email"], row["department"], row["status"], row["registered_at"]])
    buf.seek(0)
    return StreamingResponse(
        iter([buf.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": "attachment; filename=event_registrations.csv"},
    )


@router.patch("/api/coordinator/registrations/{registration_id}")
def update_registration_attendance(
    registration_id: str,
    data: RegistrationStatusRequest,
    user: dict = Depends(require_role("coordinator")),
    db: Session = Depends(get_db),
):
    club = _get_coordinator_club(db, user["sub"])
    reg = db.get(EventRegistration, registration_id)
    if reg is None:
        raise HTTPException(status_code=404, detail="Registration not found.")
    ev = db.get(Event, reg.event_id)
    if ev is None or ev.club_id != club.id:
        raise HTTPException(status_code=403, detail="You can only manage registrations for your own club events.")
    if data.status not in {"registered", "attended", "cancelled"}:
        raise HTTPException(status_code=422, detail="Invalid registration status.")
    reg.status = data.status
    if data.status == "attended":
        record_journey_step(
            db,
            student_id=reg.student_id,
            step_key="connect",
            title=f"Attended campus event: {ev.title}",
            detail=f"{club.name} · {ev.event_date}",
            reference_type="event",
            reference_id=ev.id,
        )
    db.commit()
    return {"id": reg.id, "status": reg.status}


@router.get("/api/coordinator/participation")
def coordinator_participation_history(
    user: dict = Depends(require_role("coordinator")),
    db: Session = Depends(get_db),
):
    club = _get_coordinator_club(db, user["sub"])
    events = db.scalars(select(Event).where(Event.club_id == club.id).order_by(desc(Event.event_date))).all()
    today_iso = date.today().isoformat()
    regs = (
        db.scalars(select(EventRegistration).where(EventRegistration.event_id.in_([e.id for e in events]))).all()
        if events
        else []
    )
    by_event: dict[str, dict[str, int]] = {}
    for r in regs:
        bucket = by_event.setdefault(r.event_id, {"registered": 0, "attended": 0, "cancelled": 0})
        if r.status in bucket:
            bucket[r.status] += 1

    upcoming = []
    previous = []
    for e in events:
        counts = by_event.get(e.id, {"registered": 0, "attended": 0, "cancelled": 0})
        item = {
            "id": e.id,
            "title": e.title,
            "category": e.category,
            "event_date": e.event_date,
            "event_time": e.event_time,
            "venue": e.venue,
            "capacity": e.capacity,
            "status": e.status,
            "registered_count": counts["registered"] + counts["attended"],
            "attended_count": counts["attended"],
            "cancelled_count": counts["cancelled"],
        }
        if e.event_date >= today_iso:
            upcoming.append(item)
        else:
            previous.append(item)

    return {
        "upcoming_events": upcoming,
        "previous_events": previous,
        "summary": {
            "total_events": len(events),
            "total_registrations": sum(c["registered"] + c["attended"] for c in by_event.values()),
            "total_attended": sum(c["attended"] for c in by_event.values()),
        },
    }


@router.get("/api/coordinator/announcements")
def list_announcements(user: dict = Depends(require_role("coordinator")), db: Session = Depends(get_db)):
    club = _get_coordinator_club(db, user["sub"])
    rows = db.scalars(
        select(ClubAnnouncement).where(ClubAnnouncement.club_id == club.id).order_by(desc(ClubAnnouncement.created_at))
    ).all()
    return {
        "announcements": [
            {
                "id": a.id,
                "title": a.title,
                "message": a.message,
                "audience": a.audience,
                "created_at": a.created_at.isoformat(),
            }
            for a in rows
        ]
    }


@router.post("/api/coordinator/announcements", status_code=201)
def publish_announcement(
    data: AnnouncementCreateRequest,
    user: dict = Depends(require_role("coordinator")),
    db: Session = Depends(get_db),
):
    club = _get_coordinator_club(db, user["sub"])
    ann = ClubAnnouncement(
        club_id=club.id,
        event_id=data.event_id,
        author_id=user["sub"],
        title=data.title.strip(),
        message=data.message.strip(),
        audience=data.audience,
    )
    db.add(ann)
    recipients: set[str] = set()
    if data.audience == "event_participants" and data.event_id:
        for r in db.scalars(
            select(EventRegistration).where(EventRegistration.event_id == data.event_id, EventRegistration.status == "registered")
        ).all():
            recipients.add(r.student_id)
    else:
        for m in db.scalars(
            select(ClubMembership).where(ClubMembership.club_id == club.id, ClubMembership.status == "approved")
        ).all():
            recipients.add(m.student_id)

    for sid in recipients:
        create_notification(
            db,
            user_id=sid,
            category="club",
            title=f"{club.name}: {ann.title}",
            message=ann.message,
            link="/campus-connect",
        )
    db.commit()
    return {"id": ann.id, "notified_count": len(recipients)}


@router.post("/api/coordinator/upload")
async def upload_club_media(
    file: UploadFile = File(...),
    user: dict = Depends(require_role("coordinator", "counsellor", "admin")),
):
    ext = os.path.splitext(file.filename or "")[1].lower()
    if ext not in {".png", ".jpg", ".jpeg", ".webp", ".svg"}:
        raise HTTPException(status_code=422, detail="Only PNG, JPG, JPEG, WEBP, or SVG images are permitted.")
    content = await file.read()
    if len(content) > 2 * 1024 * 1024:
        raise HTTPException(status_code=422, detail="Image size must be under 2 MB.")
    os.makedirs(settings.UPLOAD_DIR, exist_ok=True)
    safe_name = f"{uuid.uuid4().hex}{ext}"
    dest = settings.UPLOAD_DIR / safe_name
    with open(dest, "wb") as f:
        f.write(content)
    return {"url": f"/uploads/{safe_name}"}
