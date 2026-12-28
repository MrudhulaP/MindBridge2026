from datetime import datetime
from sqlalchemy import Boolean, DateTime, ForeignKey, Index, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base
from app.models.users import new_uuid, utc_now


class CounsellorAvailability(Base):
    __tablename__ = "counsellor_availability"
    __table_args__ = (
        Index("ix_availability_counsellor_day", "counsellor_id", "day_of_week"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    counsellor_id: Mapped[str] = mapped_column(String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    day_of_week: Mapped[int] = mapped_column(Integer, nullable=False)  # 0=Mon .. 6=Sun
    specific_date: Mapped[str] = mapped_column(String(10), nullable=False, default="")  # optional YYYY-MM-DD override
    start_time: Mapped[str] = mapped_column(String(16), nullable=False)  # HH:MM
    end_time: Mapped[str] = mapped_column(String(16), nullable=False)    # HH:MM
    is_blocked: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)


class Appointment(Base):
    __tablename__ = "appointments"
    __table_args__ = (
        Index("ix_appointments_student_date", "student_id", "preferred_date"),
        Index("ix_appointments_counsellor_date", "counsellor_user_id", "preferred_date"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    student_id: Mapped[str] = mapped_column(String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    counsellor_user_id: Mapped[str | None] = mapped_column(String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    counselor_name: Mapped[str] = mapped_column(String(120), nullable=False)
    preferred_date: Mapped[str] = mapped_column(String(10), nullable=False)  # YYYY-MM-DD
    preferred_time: Mapped[str] = mapped_column(String(48), nullable=False)
    reason: Mapped[str] = mapped_column(String(160), nullable=False, default="General well-being support")
    mode: Mapped[str] = mapped_column(String(24), nullable=False, default="in-person")  # in-person | online
    message: Mapped[str] = mapped_column(Text, nullable=False, default="")
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="REQUESTED")  # REQUESTED | CONFIRMED | RESCHEDULE_REQUESTED | COMPLETED | CANCELLED
    counsellor_response: Mapped[str] = mapped_column(Text, nullable=False, default="")
    suggested_date: Mapped[str] = mapped_column(String(10), nullable=False, default="")
    suggested_time: Mapped[str] = mapped_column(String(48), nullable=False, default="")
    private_notes: Mapped[str] = mapped_column(Text, nullable=False, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False)


class SupportPlan(Base):
    __tablename__ = "support_plans"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    student_id: Mapped[str] = mapped_column(String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    counsellor_id: Mapped[str] = mapped_column(String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    title: Mapped[str] = mapped_column(String(160), nullable=False)
    student_visible_summary: Mapped[str] = mapped_column(Text, nullable=False, default="")
    suggested_activities_json: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    academic_referrals: Mapped[str] = mapped_column(Text, nullable=False, default="")
    peer_recommendations: Mapped[str] = mapped_column(Text, nullable=False, default="")
    checkin_cadence: Mapped[str] = mapped_column(String(48), nullable=False, default="Weekly")
    goals_json: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    outcome_notes: Mapped[str] = mapped_column(Text, nullable=False, default="")
    counsellor_private_notes: Mapped[str] = mapped_column(Text, nullable=False, default="")
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="active")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False)


class CounsellingNote(Base):
    """Strictly confidential professional notes accessible only to the authoring/assigned counsellor."""
    __tablename__ = "counselling_notes"
    __table_args__ = (
        Index("ix_counselling_notes_student_counsellor", "student_id", "counsellor_id"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    student_id: Mapped[str] = mapped_column(String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    counsellor_id: Mapped[str] = mapped_column(String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    appointment_id: Mapped[str | None] = mapped_column(String(36), ForeignKey("appointments.id", ondelete="SET NULL"), nullable=True)
    title: Mapped[str] = mapped_column(String(160), nullable=False, default="Session note")
    content: Mapped[str] = mapped_column(Text, nullable=False)
    tags_json: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False)


class FollowUp(Base):
    __tablename__ = "followups"
    __table_args__ = (
        Index("ix_followups_student_due", "student_id", "due_date"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    student_id: Mapped[str] = mapped_column(String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    counsellor_id: Mapped[str | None] = mapped_column(String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    source: Mapped[str] = mapped_column(String(32), nullable=False, default="student_opt_in")  # student_opt_in | counsellor
    prompt_message: Mapped[str] = mapped_column(Text, nullable=False, default="Hi! Would you like to complete a quick check-in today and share how you're feeling?")
    frequency: Mapped[str] = mapped_column(String(32), nullable=False, default="weekly")  # daily | every_3_days | weekly | one_time | disabled
    due_date: Mapped[str] = mapped_column(String(10), nullable=False)
    snoozed_until: Mapped[str] = mapped_column(String(10), nullable=False, default="")
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="pending")  # pending | completed | snoozed | disabled
    counsellor_notes: Mapped[str] = mapped_column(Text, nullable=False, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
