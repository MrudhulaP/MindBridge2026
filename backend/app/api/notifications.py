from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from app.auth import current_user
from app.database import get_db
from app.models.system import Notification, NotificationPreference
from app.notifications.email_service import is_email_configured

router = APIRouter(prefix="/api/notifications", tags=["Notifications"])


class NotificationPrefsRequest(BaseModel):
    in_app_enabled: bool = True
    email_enabled: bool = False
    followup_reminders_enabled: bool = True
    event_updates_enabled: bool = True


@router.get("")
def list_notifications(
    unread_only: bool = False,
    limit: int = 30,
    user: dict = Depends(current_user),
    db: Session = Depends(get_db),
):
    if user["sub"] == "admin":
        # Env admin sees system notifications stored with link/category or empty list cleanly
        return {"notifications": [], "unread_count": 0, "email_provider_configured": is_email_configured()}

    stmt = select(Notification).where(Notification.user_id == user["sub"])
    if unread_only:
        stmt = stmt.where(Notification.is_read.is_(False))
    rows = db.scalars(stmt.order_by(desc(Notification.created_at)).limit(min(limit, 100))).all()
    unread_count = sum(1 for r in rows if not r.is_read)
    if unread_only:
        all_unread = db.scalars(
            select(Notification).where(Notification.user_id == user["sub"], Notification.is_read.is_(False))
        ).all()
        unread_count = len(all_unread)

    return {
        "notifications": [
            {
                "id": r.id,
                "category": r.category,
                "title": r.title,
                "message": r.message,
                "link": r.link,
                "is_read": r.is_read,
                "email_status": r.email_status,
                "created_at": r.created_at.isoformat(),
            }
            for r in rows
        ],
        "unread_count": unread_count,
        "email_provider_configured": is_email_configured(),
    }


@router.patch("/{notification_id}/read")
def mark_read(notification_id: str, user: dict = Depends(current_user), db: Session = Depends(get_db)):
    if user["sub"] == "admin":
        return {"status": "ok"}
    notif = db.get(Notification, notification_id)
    if notif is None or notif.user_id != user["sub"]:
        raise HTTPException(status_code=404, detail="Notification not found.")
    notif.is_read = True
    db.commit()
    return {"id": notif.id, "is_read": True}


@router.post("/read-all")
def mark_all_read(user: dict = Depends(current_user), db: Session = Depends(get_db)):
    if user["sub"] == "admin":
        return {"updated": 0}
    rows = db.scalars(
        select(Notification).where(Notification.user_id == user["sub"], Notification.is_read.is_(False))
    ).all()
    for row in rows:
        row.is_read = True
    db.commit()
    return {"updated": len(rows)}


@router.get("/preferences")
def get_preferences(user: dict = Depends(current_user), db: Session = Depends(get_db)):
    if user["sub"] == "admin":
        return {
            "in_app_enabled": True,
            "email_enabled": False,
            "followup_reminders_enabled": False,
            "event_updates_enabled": False,
            "email_provider_configured": is_email_configured(),
        }
    prefs = db.get(NotificationPreference, user["sub"])
    if prefs is None:
        prefs = NotificationPreference(user_id=user["sub"])
        db.add(prefs)
        db.commit()
        db.refresh(prefs)
    return {
        "in_app_enabled": prefs.in_app_enabled,
        "email_enabled": prefs.email_enabled,
        "followup_reminders_enabled": prefs.followup_reminders_enabled,
        "event_updates_enabled": prefs.event_updates_enabled,
        "email_provider_configured": is_email_configured(),
    }


@router.put("/preferences")
def update_preferences(
    data: NotificationPrefsRequest,
    user: dict = Depends(current_user),
    db: Session = Depends(get_db),
):
    if user["sub"] == "admin":
        return data.model_dump()
    prefs = db.get(NotificationPreference, user["sub"])
    if prefs is None:
        prefs = NotificationPreference(user_id=user["sub"])
        db.add(prefs)
    prefs.in_app_enabled = data.in_app_enabled
    prefs.email_enabled = data.email_enabled
    prefs.followup_reminders_enabled = data.followup_reminders_enabled
    prefs.event_updates_enabled = data.event_updates_enabled
    db.commit()
    return {
        "in_app_enabled": prefs.in_app_enabled,
        "email_enabled": prefs.email_enabled,
        "followup_reminders_enabled": prefs.followup_reminders_enabled,
        "event_updates_enabled": prefs.event_updates_enabled,
        "email_provider_configured": is_email_configured(),
    }
