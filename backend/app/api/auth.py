import hashlib
import hmac
import json
import re
import uuid
from datetime import datetime, timezone
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.auth import create_token, current_user, hash_password, require_role, verify_password
from app.core.config import settings
from app.database import get_db
from app.models.campus import Club
from app.models.system import AdminInvitation, NotificationPreference, PlatformSetting
from app.models.users import (
    ClubCoordinatorProfile,
    ConsentRecord,
    CounsellorProfile,
    StudentProfile,
    User,
)
from app.schemas.auth import (
    AcceptAdminInviteRequest,
    ConsentUpdateRequest,
    CoordinatorRegisterRequest,
    CounsellorRegisterRequest,
    ProfileUpdateRequest,
    RoleLoginRequest,
    StudentLoginRequest,
    StudentRegisterRequest,
    SuperAdminSetupRequest,
)
from app.services.audit import log_activity
from app.services.notifications import create_notification

router = APIRouter(prefix="/api/auth", tags=["Authentication & Profiles"])

ALLOWED_CONSENT_SCOPES = {
    "share_checkins_with_counsellor",
    "share_reflections_with_counsellor",
    "followup_reminders",
    "anonymous_research",
}


def normalize_email(email: str) -> str:
    normalized = email.strip().lower()
    if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", normalized):
        raise HTTPException(status_code=422, detail="Enter a valid email address.")
    return normalized


def build_auth_payload(user: User, db: Session) -> dict:
    user_data = {
        "id": user.id,
        "role": user.role,
        "name": user.name,
        "email": user.email,
        "status": user.status,
        "is_super_admin": user.role == "super_admin",
    }
    if user.role == "student" and user.student_profile:
        sp = user.student_profile
        user_data["profile"] = {
            "usn": sp.usn,
            "department": sp.department,
            "year_of_study": sp.year_of_study,
            "semester": sp.semester,
            "section": sp.section,
            "phone": sp.phone,
            "bio": sp.bio,
        }
    elif user.role == "counsellor" and user.counsellor_profile:
        cp = user.counsellor_profile
        user_data["profile"] = {
            "designation": cp.designation,
            "department": cp.department,
            "areas_of_support": json.loads(cp.areas_of_support_json or "[]"),
            "availability_summary": cp.availability_summary,
            "contact_info": cp.contact_info,
            "profile_picture_url": cp.profile_picture_url,
            "bio": cp.bio,
            "is_approved": cp.is_approved,
        }
    elif user.role == "coordinator" and user.coordinator_profile:
        cop = user.coordinator_profile
        club = db.scalar(select(Club).where(Club.coordinator_id == user.id))
        user_data["profile"] = {
            "club_name": cop.club_name,
            "club_category": cop.club_category,
            "department": cop.department,
            "contact_info": cop.contact_info,
            "is_approved": cop.is_approved,
            "club_id": club.id if club else None,
        }
    return {
        "token": create_token(user.id, user.role, user.name, user.email),
        "user": user_data,
    }


def _register_student_impl(data: StudentRegisterRequest, db: Session) -> dict:
    allow_setting = db.get(PlatformSetting, "allow_student_signup")
    if allow_setting and allow_setting.value.lower() == "false":
        raise HTTPException(status_code=403, detail="Student self-registration is currently disabled.")

    email = normalize_email(data.email)
    name = data.name.strip()
    if len(name) < 2:
        raise HTTPException(status_code=422, detail="Please enter your full name.")

    usn = (data.usn or "").strip().upper()
    if not usn:
        usn = f"MB-{uuid.uuid4().hex[:8].upper()}"

    if db.scalar(select(User).where(User.email == email)):
        raise HTTPException(status_code=409, detail="An account with this email already exists.")
    if db.scalar(select(StudentProfile).where(StudentProfile.usn == usn)):
        raise HTTPException(status_code=409, detail="An account with this USN / Student ID already exists.")

    user = User(
        name=name,
        email=email,
        password_hash=hash_password(data.password),
        role="student",
        status="active",
    )
    db.add(user)
    db.flush()

    db.add(
        StudentProfile(
            user_id=user.id,
            usn=usn,
            department=data.department.strip() or "General Studies",
            year_of_study=data.year_of_study,
            semester=data.semester,
            section=data.section.strip() or "A",
        )
    )
    db.add(NotificationPreference(user_id=user.id))
    for scope, granted in [
        ("share_checkins_with_counsellor", False),
        ("share_reflections_with_counsellor", False),
        ("followup_reminders", True),
        ("anonymous_research", True),
    ]:
        db.add(ConsentRecord(student_id=user.id, scope=scope, granted=granted))

    log_activity(db, user_id=user.id, actor_role="student", action="student_registered", target_type="user", target_id=user.id)
    db.commit()
    db.refresh(user)
    return build_auth_payload(user, db)


@router.post("/student/signup", status_code=201)
def student_signup(data: StudentRegisterRequest, db: Session = Depends(get_db)):
    return _register_student_impl(data, db)


@router.post("/student/register", status_code=201)
def student_register(data: StudentRegisterRequest, db: Session = Depends(get_db)):
    return _register_student_impl(data, db)


@router.post("/student/login")
def student_login(data: StudentLoginRequest, db: Session = Depends(get_db)):
    raw_identifier = (data.identifier or data.email or "").strip()
    if not raw_identifier:
        raise HTTPException(status_code=422, detail="Enter your college email or USN / Student ID.")

    user = None
    if "@" in raw_identifier:
        user = db.scalar(select(User).where(User.email == raw_identifier.lower(), User.role == "student"))
    else:
        sp = db.scalar(select(StudentProfile).where(StudentProfile.usn == raw_identifier.upper()))
        if sp:
            user = db.get(User, sp.user_id)

    if user is None or user.role != "student" or not verify_password(data.password, user.password_hash):
        raise HTTPException(status_code=401, detail="Email/Student ID or password is incorrect.")
    if user.status != "active":
        raise HTTPException(status_code=403, detail="Your student account is inactive. Contact administration.")

    log_activity(db, user_id=user.id, actor_role="student", action="student_login", target_type="user", target_id=user.id)
    db.commit()
    return build_auth_payload(user, db)


@router.post("/counsellor/register", status_code=201)
def counsellor_register(data: CounsellorRegisterRequest, db: Session = Depends(get_db)):
    email = normalize_email(data.email)
    if db.scalar(select(User).where(User.email == email)):
        raise HTTPException(status_code=409, detail="An account with this email already exists.")

    require_approval = db.get(PlatformSetting, "require_counsellor_approval")
    needs_approval = not (require_approval and require_approval.value.lower() == "false")

    user = User(
        name=data.name.strip(),
        email=email,
        password_hash=hash_password(data.password),
        role="counsellor",
        status="pending" if needs_approval else "active",
    )
    db.add(user)
    db.flush()

    db.add(
        CounsellorProfile(
            user_id=user.id,
            designation=data.designation.strip(),
            department=data.department.strip(),
            areas_of_support_json=json.dumps(data.areas_of_support or ["General Support"]),
            availability_summary=data.availability_summary.strip(),
            contact_info=data.contact_info.strip(),
            bio=data.bio.strip(),
            is_approved=not needs_approval,
        )
    )
    db.add(NotificationPreference(user_id=user.id))
    for admin_user in db.scalars(select(User).where(User.role.in_(["admin", "super_admin"]), User.status == "active")).all():
        create_notification(
            db,
            user_id=admin_user.id,
            category="account",
            title="New counsellor approval request",
            message=f"{user.name} ({data.department.strip()}) registered as a counsellor.",
            link="/institution",
        )
    log_activity(db, user_id=user.id, actor_role="counsellor", action="counsellor_applied", target_type="user", target_id=user.id)
    db.commit()

    return {
        "message": "Counsellor registration submitted. An administrator must approve your account before you can sign in."
        if needs_approval
        else "Counsellor account created and active.",
        "status": user.status,
        "requires_approval": needs_approval,
    }


@router.post("/counsellor/login")
def counsellor_login(data: RoleLoginRequest, db: Session = Depends(get_db)):
    email = normalize_email(data.email)
    user = db.scalar(select(User).where(User.email == email, User.role == "counsellor"))
    if user is None or not verify_password(data.password, user.password_hash):
        raise HTTPException(status_code=401, detail="Email or password is incorrect.")
    if user.status == "pending" or (user.counsellor_profile and not user.counsellor_profile.is_approved):
        raise HTTPException(status_code=403, detail="Your counsellor account is pending administrator approval.")
    if user.status != "active":
        raise HTTPException(status_code=403, detail="Your counsellor account is inactive.")

    log_activity(db, user_id=user.id, actor_role="counsellor", action="counsellor_login", target_type="user", target_id=user.id)
    db.commit()
    return build_auth_payload(user, db)


@router.post("/coordinator/register", status_code=201)
def coordinator_register(data: CoordinatorRegisterRequest, db: Session = Depends(get_db)):
    email = normalize_email(data.email)
    if db.scalar(select(User).where(User.email == email)):
        raise HTTPException(status_code=409, detail="An account with this email already exists.")
    if db.scalar(select(Club).where(Club.name == data.club_name.strip())):
        raise HTTPException(status_code=409, detail="A club with this name already exists.")

    require_approval = db.get(PlatformSetting, "require_club_approval")
    needs_approval = not (require_approval and require_approval.value.lower() == "false")

    user = User(
        name=data.name.strip(),
        email=email,
        password_hash=hash_password(data.password),
        role="coordinator",
        status="pending" if needs_approval else "active",
    )
    db.add(user)
    db.flush()

    db.add(
        ClubCoordinatorProfile(
            user_id=user.id,
            club_name=data.club_name.strip(),
            club_category=data.club_category.strip(),
            department=data.department.strip(),
            contact_info=data.contact_info.strip(),
            is_approved=not needs_approval,
        )
    )
    db.add(
        Club(
            coordinator_id=user.id,
            name=data.club_name.strip(),
            category=data.club_category.strip(),
            department=data.department.strip(),
            description=f"{data.club_name.strip()} student community.",
            contact_email=email,
            status="pending" if needs_approval else "approved",
        )
    )
    db.add(NotificationPreference(user_id=user.id))
    for admin_user in db.scalars(select(User).where(User.role.in_(["admin", "super_admin"]), User.status == "active")).all():
        create_notification(
            db,
            user_id=admin_user.id,
            category="club",
            title="New club & coordinator approval request",
            message=f"{user.name} requested approval for {data.club_name.strip()}.",
            link="/institution",
        )
    log_activity(db, user_id=user.id, actor_role="coordinator", action="coordinator_applied", target_type="user", target_id=user.id)
    db.commit()

    return {
        "message": "Club coordinator registration submitted for administrator approval."
        if needs_approval
        else "Club coordinator account created and approved.",
        "status": user.status,
        "requires_approval": needs_approval,
    }


@router.post("/coordinator/login")
def coordinator_login(data: RoleLoginRequest, db: Session = Depends(get_db)):
    email = normalize_email(data.email)
    user = db.scalar(select(User).where(User.email == email, User.role == "coordinator"))
    if user is None or not verify_password(data.password, user.password_hash):
        raise HTTPException(status_code=401, detail="Email or password is incorrect.")
    if user.status == "pending" or (user.coordinator_profile and not user.coordinator_profile.is_approved):
        raise HTTPException(status_code=403, detail="Your club coordinator account is awaiting administrator approval.")
    if user.status != "active":
        raise HTTPException(status_code=403, detail="Your coordinator account is inactive.")

    log_activity(db, user_id=user.id, actor_role="coordinator", action="coordinator_login", target_type="user", target_id=user.id)
    db.commit()
    return build_auth_payload(user, db)


@router.post("/admin/login")
def admin_login(data: RoleLoginRequest, db: Session = Depends(get_db)):
    admin_email = settings.admin_email
    admin_password = settings.admin_password
    email = normalize_email(data.email)

    # First check env-configured root admin
    if admin_email and admin_password:
        if hmac.compare_digest(email, admin_email) and hmac.compare_digest(data.password, admin_password):
            log_activity(db, user_id="admin", actor_role="super_admin", action="admin_login", target_type="system", target_id="admin")
            db.commit()
            return {
                "token": create_token("admin", "admin", "Administrator", email),
                "user": {"id": "admin", "role": "admin", "name": "Administrator", "email": email, "status": "active", "is_super_admin": True},
            }

    # Also support DB-stored admin / super_admin users
    db_admin = db.scalar(select(User).where(User.email == email, User.role.in_(["admin", "super_admin"])))
    if db_admin and db_admin.status == "active" and verify_password(data.password, db_admin.password_hash):
        log_activity(db, user_id=db_admin.id, actor_role=db_admin.role, action="admin_login", target_type="user", target_id=db_admin.id)
        db.commit()
        return build_auth_payload(db_admin, db)

    if (not admin_email or not admin_password) and db.scalar(select(User).where(User.role.in_(["admin", "super_admin"]))) is None:
        raise HTTPException(status_code=503, detail="No administrator exists yet. Complete one-time Super Admin setup first.")
    raise HTTPException(status_code=401, detail="Email or password is incorrect.")


@router.get("/admin/setup-status")
def admin_setup_status(db: Session = Depends(get_db)):
    has_env_admin = bool(settings.admin_email and settings.admin_password)
    has_db_admin = db.scalar(select(User.id).where(User.role.in_(["admin", "super_admin"]))) is not None
    return {
        "has_admin": has_env_admin or has_db_admin,
        "initial_setup_available": not (has_env_admin or has_db_admin),
    }


@router.post("/admin/setup", status_code=201)
def initial_super_admin_setup(data: SuperAdminSetupRequest, db: Session = Depends(get_db)):
    has_env_admin = bool(settings.admin_email and settings.admin_password)
    has_db_admin = db.scalar(select(User.id).where(User.role.in_(["admin", "super_admin"]))) is not None
    if has_env_admin or has_db_admin:
        raise HTTPException(status_code=403, detail="Initial setup is locked because an administrator already exists. Use an invitation from a Super Admin.")

    email = normalize_email(data.email)
    if db.scalar(select(User).where(User.email == email)):
        raise HTTPException(status_code=409, detail="An account with this email already exists.")

    user = User(
        name=data.name.strip(),
        email=email,
        password_hash=hash_password(data.password),
        role="super_admin",
        status="active",
    )
    db.add(user)
    db.flush()
    db.add(NotificationPreference(user_id=user.id))
    log_activity(db, user_id=user.id, actor_role="super_admin", action="super_admin_initialized", target_type="user", target_id=user.id)
    db.commit()
    db.refresh(user)
    return build_auth_payload(user, db)


@router.post("/admin/accept-invite", status_code=201)
def accept_admin_invite(data: AcceptAdminInviteRequest, db: Session = Depends(get_db)):
    token_hash = hashlib.sha256(data.token.strip().encode()).hexdigest()
    invite = db.scalar(select(AdminInvitation).where(AdminInvitation.token_hash == token_hash))
    if invite is None or invite.accepted_at is not None:
        raise HTTPException(status_code=404, detail="Invalid or already-used administrator invitation.")

    expires = invite.expires_at
    if expires.tzinfo is None:
        expires = expires.replace(tzinfo=timezone.utc)
    if expires < datetime.now(timezone.utc):
        raise HTTPException(status_code=410, detail="This administrator invitation has expired.")

    if db.scalar(select(User).where(User.email == invite.email)):
        raise HTTPException(status_code=409, detail="An account with this email already exists.")

    user = User(
        name=data.name.strip(),
        email=invite.email,
        password_hash=hash_password(data.password),
        role=invite.role if invite.role in {"admin", "super_admin"} else "admin",
        status="active",
    )
    db.add(user)
    db.flush()
    db.add(NotificationPreference(user_id=user.id))
    invite.accepted_at = datetime.now(timezone.utc)
    log_activity(db, user_id=user.id, actor_role=user.role, action="admin_invite_accepted", target_type="user", target_id=user.id)
    db.commit()
    db.refresh(user)
    return build_auth_payload(user, db)


@router.post("/logout")
def logout(user: dict = Depends(current_user), db: Session = Depends(get_db)):
    log_activity(db, user_id=user["sub"], actor_role=user["role"], action="logout", target_type="user", target_id=user["sub"])
    db.commit()
    return {"message": "Signed out."}


@router.get("/me")
def get_me(user: dict = Depends(current_user), db: Session = Depends(get_db)):
    if user["sub"] == "admin":
        return {"user": {"id": "admin", "role": "admin", "name": user["name"], "email": user["email"], "status": "active", "is_super_admin": True}}
    db_user = db.get(User, user["sub"])
    if db_user is None:
        raise HTTPException(status_code=404, detail="User not found.")
    return {"user": build_auth_payload(db_user, db)["user"]}


@router.put("/profile")
def update_profile(data: ProfileUpdateRequest, user: dict = Depends(current_user), db: Session = Depends(get_db)):
    if user["sub"] == "admin":
        raise HTTPException(status_code=400, detail="Environment admin profile cannot be edited here.")
    db_user = db.get(User, user["sub"])
    if db_user is None:
        raise HTTPException(status_code=404, detail="User not found.")

    if data.name:
        db_user.name = data.name.strip()

    if db_user.role == "student" and db_user.student_profile:
        sp = db_user.student_profile
        if data.department is not None:
            sp.department = data.department.strip()
        if data.year_of_study is not None:
            sp.year_of_study = data.year_of_study
        if data.semester is not None:
            sp.semester = data.semester
        if data.section is not None:
            sp.section = data.section.strip()
        if data.phone is not None:
            sp.phone = data.phone.strip()
        if data.bio is not None:
            sp.bio = data.bio.strip()
    elif db_user.role == "counsellor" and db_user.counsellor_profile:
        cp = db_user.counsellor_profile
        if data.designation is not None:
            cp.designation = data.designation.strip()
        if data.department is not None:
            cp.department = data.department.strip()
        if data.areas_of_support is not None:
            cp.areas_of_support_json = json.dumps(data.areas_of_support)
        if data.availability_summary is not None:
            cp.availability_summary = data.availability_summary.strip()
        if data.contact_info is not None:
            cp.contact_info = data.contact_info.strip()
        if data.profile_picture_url is not None:
            cp.profile_picture_url = data.profile_picture_url.strip()
        if data.bio is not None:
            cp.bio = data.bio.strip()
    elif db_user.role == "coordinator" and db_user.coordinator_profile:
        cop = db_user.coordinator_profile
        if data.department is not None:
            cop.department = data.department.strip()
        if data.contact_info is not None:
            cop.contact_info = data.contact_info.strip()

    db.commit()
    db.refresh(db_user)
    return {"user": build_auth_payload(db_user, db)["user"]}


@router.get("/consent")
def list_consents(user: dict = Depends(require_role("student")), db: Session = Depends(get_db)):
    records = db.scalars(select(ConsentRecord).where(ConsentRecord.student_id == user["sub"])).all()
    return {
        "consents": [
            {"scope": r.scope, "granted": r.granted, "updated_at": r.updated_at.isoformat()}
            for r in records
        ]
    }


@router.put("/consent")
def update_consent(data: ConsentUpdateRequest, user: dict = Depends(require_role("student")), db: Session = Depends(get_db)):
    if data.scope not in ALLOWED_CONSENT_SCOPES:
        raise HTTPException(status_code=422, detail=f"Unsupported consent scope: {data.scope}")
    rec = db.scalar(
        select(ConsentRecord).where(
            ConsentRecord.student_id == user["sub"],
            ConsentRecord.scope == data.scope,
        )
    )
    if rec is None:
        rec = ConsentRecord(student_id=user["sub"], scope=data.scope, granted=data.granted)
        db.add(rec)
    else:
        rec.granted = data.granted
    log_activity(
        db,
        user_id=user["sub"],
        actor_role="student",
        action="consent_updated",
        target_type="consent",
        target_id=data.scope,
        details={"granted": data.granted},
    )
    db.commit()
    return {"scope": rec.scope, "granted": rec.granted}
