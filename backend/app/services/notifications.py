from sqlalchemy.orm import Session

from app.models.system import Notification, NotificationPreference
from app.models.users import User
from app.notifications.email_service import send_email_notification


def create_notification(
    db: Session,
    *,
    user_id: str,
    title: str,
    message: str,
    category: str = "general",
    link: str = "",
) -> Notification | None:
    if not user_id or user_id == "admin":
        return None

    prefs = db.get(NotificationPreference, user_id)
    if prefs and not prefs.in_app_enabled:
        return None

    email_status = "not_requested"
    if prefs and prefs.email_enabled:
        user = db.get(User, user_id)
        if user and user.email:
            email_status, _ = send_email_notification(
                to_email=user.email,
                subject=f"MindBridge: {title}",
                body=message,
            )

    notif = Notification(
        user_id=user_id,
        category=category,
        title=title,
        message=message,
        link=link,
        email_status=email_status,
    )
    db.add(notif)
    return notif
