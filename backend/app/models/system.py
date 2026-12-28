from datetime import datetime
from sqlalchemy import Boolean, DateTime, ForeignKey, Index, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base
from app.models.users import new_uuid, utc_now


class AppConfig(Base):
    __tablename__ = "app_config"

    key: Mapped[str] = mapped_column(String(120), primary_key=True)
    value: Mapped[str] = mapped_column(Text, nullable=False)


class PlatformSetting(Base):
    __tablename__ = "platform_settings"

    key: Mapped[str] = mapped_column(String(120), primary_key=True)
    value: Mapped[str] = mapped_column(Text, nullable=False)
    description: Mapped[str] = mapped_column(String(255), nullable=False, default="")
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False)


class Notification(Base):
    __tablename__ = "notifications"
    __table_args__ = (
        Index("ix_notifications_user_read", "user_id", "is_read", "created_at"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    user_id: Mapped[str] = mapped_column(String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    category: Mapped[str] = mapped_column(String(48), nullable=False, default="general")
    title: Mapped[str] = mapped_column(String(160), nullable=False)
    message: Mapped[str] = mapped_column(Text, nullable=False)
    link: Mapped[str] = mapped_column(String(255), nullable=False, default="")
    is_read: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    email_status: Mapped[str] = mapped_column(String(48), nullable=False, default="not_requested")  # not_requested | sent | skipped_unconfigured | failed
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)


class NotificationPreference(Base):
    __tablename__ = "notification_preferences"

    user_id: Mapped[str] = mapped_column(String(36), ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    in_app_enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    email_enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    followup_reminders_enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    event_updates_enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False)


class AnonymousSurvey(Base):
    __tablename__ = "anonymous_surveys"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    title: Mapped[str] = mapped_column(String(160), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)


class AnonymousSurveyResponse(Base):
    """Intentionally has NO user_id / student_id foreign key to preserve strict anonymity."""
    __tablename__ = "anonymous_survey_responses"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    survey_id: Mapped[str] = mapped_column(String(36), ForeignKey("anonymous_surveys.id", ondelete="CASCADE"), nullable=False, index=True)
    academic_pressure_rating: Mapped[int] = mapped_column(Integer, nullable=False)  # 1-5
    campus_environment_rating: Mapped[int] = mapped_column(Integer, nullable=False)  # 1-5
    support_availability_rating: Mapped[int] = mapped_column(Integer, nullable=False)  # 1-5
    needs_academic_mentoring: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    interested_in_peer_support: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    participates_in_campus_activities: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    most_needed_resource: Mapped[str] = mapped_column(String(80), nullable=False, default="Academic mentoring")
    optional_feedback: Mapped[str] = mapped_column(Text, nullable=False, default="")
    submitted_date: Mapped[str] = mapped_column(String(10), nullable=False)  # YYYY-MM-DD (coarse bucket only)


class AdminInvitation(Base):
    """One-time secure invitation token created by a Super Admin to onboard another Admin."""
    __tablename__ = "admin_invitations"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    email: Mapped[str] = mapped_column(String(254), nullable=False, index=True)
    role: Mapped[str] = mapped_column(String(32), nullable=False, default="admin")  # admin | super_admin
    token_hash: Mapped[str] = mapped_column(String(128), unique=True, nullable=False)
    invited_by: Mapped[str] = mapped_column(String(64), nullable=False, default="super_admin")
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    accepted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)
