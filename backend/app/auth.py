import base64
import hashlib
import hmac
import json
import secrets
import time
from typing import Optional

from fastapi import Depends, Header, HTTPException
from sqlalchemy.orm import Session

from app.core.config import settings
from app.database import get_db, token_secret
from app.models.users import User


TOKEN_LIFETIME_SECONDS = settings.TOKEN_LIFETIME_SECONDS


def hash_password(password: str) -> str:
    salt = secrets.token_bytes(16)
    hashed = hashlib.scrypt(password.encode(), salt=salt, n=2**14, r=8, p=1)
    return "scrypt${}${}".format(
        base64.urlsafe_b64encode(salt).decode(),
        base64.urlsafe_b64encode(hashed).decode(),
    )


def verify_password(password: str, stored_hash: str) -> bool:
    try:
        algorithm, salt_text, hash_text = stored_hash.split("$")
        if algorithm != "scrypt":
            return False
        salt = base64.urlsafe_b64decode(salt_text)
        expected = base64.urlsafe_b64decode(hash_text)
        actual = hashlib.scrypt(password.encode(), salt=salt, n=2**14, r=8, p=1)
        return hmac.compare_digest(actual, expected)
    except (ValueError, TypeError):
        return False


def create_token(user_id: str, role: str, name: str, email: str) -> str:
    payload = {
        "sub": str(user_id),
        "role": role,
        "name": name,
        "email": email,
        "iat": int(time.time()),
        "exp": int(time.time()) + TOKEN_LIFETIME_SECONDS,
    }
    encoded = base64.urlsafe_b64encode(
        json.dumps(payload, separators=(",", ":")).encode()
    ).decode().rstrip("=")
    signature = hmac.new(
        token_secret().encode(), encoded.encode(), hashlib.sha256
    ).hexdigest()
    return f"{encoded}.{signature}"


def read_token(token: str) -> dict | None:
    try:
        encoded, signature = token.split(".", 1)
        expected = hmac.new(
            token_secret().encode(), encoded.encode(), hashlib.sha256
        ).hexdigest()
        if not hmac.compare_digest(signature, expected):
            return None
        payload = json.loads(
            base64.urlsafe_b64decode(encoded + "=" * (-len(encoded) % 4))
        )
        if payload.get("exp", 0) <= time.time():
            return None
        return payload
    except (ValueError, TypeError, json.JSONDecodeError):
        return None


def current_user(
    authorization: Optional[str] = Header(default=None),
    db: Session = Depends(get_db),
) -> dict:
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Please sign in to continue.")
    payload = read_token(authorization[7:])
    if payload is None:
        raise HTTPException(status_code=401, detail="Your session has expired. Please sign in again.")

    # Env-configured root admin is valid as long as credentials exist
    if payload.get("role") in {"admin", "super_admin"} and payload.get("sub") == "admin":
        return {
            **payload,
            "is_super_admin": True,
        }

    user = db.get(User, str(payload.get("sub")))
    if user is None:
        raise HTTPException(status_code=401, detail="Account no longer exists. Please sign in again.")
    if user.status == "pending":
        raise HTTPException(status_code=403, detail="Your account is awaiting administrator approval.")
    if user.status != "active":
        raise HTTPException(status_code=403, detail="Your account is currently inactive. Contact an administrator.")

    return {
        "sub": user.id,
        "role": user.role,
        "name": user.name,
        "email": user.email,
        "is_super_admin": user.role == "super_admin" or user.id == "admin",
    }


def require_role(*allowed_roles: str):
    def check_role(user: dict = Depends(current_user)) -> dict:
        role = user.get("role")
        if role in allowed_roles:
            return user
        if role == "super_admin" and "admin" in allowed_roles:
            return user
        raise HTTPException(
            status_code=403,
            detail="You do not have permission to access this resource.",
        )

    return check_role


def require_super_admin(user: dict = Depends(current_user)) -> dict:
    if user.get("is_super_admin") or user.get("role") == "super_admin" or user.get("sub") == "admin":
        return user
    raise HTTPException(
        status_code=403,
        detail="Super Admin permission is required for this action.",
    )
