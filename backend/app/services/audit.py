import json
from sqlalchemy.orm import Session
from app.models.users import ActivityLog


def log_activity(
    db: Session,
    *,
    user_id: str | None,
    actor_role: str,
    action: str,
    target_type: str = "",
    target_id: str = "",
    details: dict | None = None,
):
    safe_user_id = None if (not user_id or user_id == "admin") else str(user_id)
    db.add(
        ActivityLog(
            user_id=safe_user_id,
            actor_role=actor_role,
            action=action,
            target_type=target_type,
            target_id=str(target_id or ""),
            details_json=json.dumps(details or {}),
        )
    )
