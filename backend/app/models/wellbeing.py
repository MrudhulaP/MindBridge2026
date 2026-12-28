from datetime import datetime
from sqlalchemy import Boolean, DateTime, Float, ForeignKey, Index, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base
from app.models.users import new_uuid, utc_now


class MoodCheckin(Base):
    __tablename__ = "mood_checkins"
    __table_args__ = (
        Index("ix_mood_checkins_student_created", "student_id", "created_at"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    student_id: Mapped[str] = mapped_column(String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    cadence: Mapped[str] = mapped_column(String(20), nullable=False, default="daily")  # daily | weekly
    mood_label: Mapped[str] = mapped_column(String(48), nullable=False, default="Okay")
    mood_score: Mapped[float] = mapped_column(Float, nullable=False, default=3.0)
    academic_pressure: Mapped[float] = mapped_column(Float, nullable=False, default=3.0)
    stress_level: Mapped[float] = mapped_column(Float, nullable=False, default=3.0)
    sleep_quality: Mapped[float] = mapped_column(Float, nullable=False, default=3.0)
    energy_level: Mapped[float] = mapped_column(Float, nullable=False, default=3.0)
    study_life_balance: Mapped[float] = mapped_column(Float, nullable=False, default=3.0)
    concentration: Mapped[float] = mapped_column(Float, nullable=False, default=3.0)
    social_connection: Mapped[float] = mapped_column(Float, nullable=False, default=3.0)
    overall_wellbeing: Mapped[float] = mapped_column(Float, nullable=False, default=3.0)
    support_level: Mapped[str] = mapped_column(String(24), nullable=False, default="Moderate")
    well_being_score: Mapped[float] = mapped_column(Float, nullable=False, default=3.0)
    note: Mapped[str] = mapped_column(Text, nullable=False, default="")
    checkin_date: Mapped[str] = mapped_column(String(10), nullable=False, index=True)  # YYYY-MM-DD
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)


class Assessment(Base):
    __tablename__ = "assessments"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    student_id: Mapped[str] = mapped_column(String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    checkin_id: Mapped[str | None] = mapped_column(String(36), ForeignKey("mood_checkins.id", ondelete="SET NULL"), nullable=True)
    assessment_type: Mapped[str] = mapped_column(String(48), nullable=False, default="structured_checkin")
    summary_text: Mapped[str] = mapped_column(Text, nullable=False, default="")
    support_level: Mapped[str] = mapped_column(String(24), nullable=False, default="Moderate")
    well_being_score: Mapped[float] = mapped_column(Float, nullable=False, default=3.0)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)

    responses: Mapped[list["AssessmentResponse"]] = relationship(back_populates="assessment", cascade="all, delete-orphan")


class AssessmentResponse(Base):
    __tablename__ = "assessment_responses"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    assessment_id: Mapped[str] = mapped_column(String(36), ForeignKey("assessments.id", ondelete="CASCADE"), nullable=False, index=True)
    question_key: Mapped[str] = mapped_column(String(64), nullable=False)
    question_label: Mapped[str] = mapped_column(String(255), nullable=False)
    answer_value: Mapped[str] = mapped_column(String(255), nullable=False)
    numeric_score: Mapped[float | None] = mapped_column(Float, nullable=True)

    assessment: Mapped["Assessment"] = relationship(back_populates="responses")


class StudentReflection(Base):
    __tablename__ = "student_reflections"
    __table_args__ = (
        Index("ix_reflections_student_created", "student_id", "created_at"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    student_id: Mapped[str] = mapped_column(String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    title: Mapped[str] = mapped_column(String(160), nullable=False, default="Personal reflection")
    content: Mapped[str] = mapped_column(Text, nullable=False)
    mood_tag: Mapped[str] = mapped_column(String(48), nullable=False, default="")
    selected_category: Mapped[str] = mapped_column(String(80), nullable=False, default="")
    nlp_concern: Mapped[str] = mapped_column(String(80), nullable=False, default="General well-being")
    nlp_confidence: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    observed_areas_json: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    explanation: Mapped[str] = mapped_column(Text, nullable=False, default="")
    low_confidence: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    crisis_flagged: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    is_shared_with_counsellor: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False)


class SupportResource(Base):
    __tablename__ = "support_resources"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    title: Mapped[str] = mapped_column(String(160), nullable=False)
    category: Mapped[str] = mapped_column(String(64), nullable=False, index=True)  # self-help | peer | academic | professional | campus | emergency
    concern_tags_json: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    resource_type: Mapped[str] = mapped_column(String(48), nullable=False, default="Guide")
    duration: Mapped[str] = mapped_column(String(48), nullable=False, default="5 min")
    description: Mapped[str] = mapped_column(Text, nullable=False)
    steps_json: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    external_url: Mapped[str] = mapped_column(String(500), nullable=False, default="")
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)


class Recommendation(Base):
    __tablename__ = "recommendations"
    __table_args__ = (
        Index("ix_recommendations_student", "student_id", "created_at"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    student_id: Mapped[str] = mapped_column(String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    resource_id: Mapped[str | None] = mapped_column(String(36), ForeignKey("support_resources.id", ondelete="SET NULL"), nullable=True)
    source_type: Mapped[str] = mapped_column(String(48), nullable=False, default="checkin")  # checkin | reflection | rule_engine
    concern_category: Mapped[str] = mapped_column(String(80), nullable=False, default="General well-being")
    title: Mapped[str] = mapped_column(String(160), nullable=False)
    target_category: Mapped[str] = mapped_column(String(48), nullable=False, default="self-help")
    reason: Mapped[str] = mapped_column(Text, nullable=False)
    saved: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    completed: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    accepted: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)


class StudentGoal(Base):
    __tablename__ = "student_goals"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    student_id: Mapped[str] = mapped_column(String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    title: Mapped[str] = mapped_column(String(160), nullable=False)
    category: Mapped[str] = mapped_column(String(64), nullable=False, default="Well-being")
    target_count: Mapped[int] = mapped_column(Integer, nullable=False, default=5)
    current_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="active")  # active | completed
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)


class SupportJourneyEvent(Base):
    __tablename__ = "support_journey_events"
    __table_args__ = (
        Index("ix_journey_student_created", "student_id", "created_at"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    student_id: Mapped[str] = mapped_column(String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    step_key: Mapped[str] = mapped_column(String(48), nullable=False)  # identify | understand | recommend | connect | support | followup | track
    title: Mapped[str] = mapped_column(String(160), nullable=False)
    detail: Mapped[str] = mapped_column(Text, nullable=False, default="")
    reference_type: Mapped[str] = mapped_column(String(48), nullable=False, default="")
    reference_id: Mapped[str] = mapped_column(String(64), nullable=False, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)


class ModelPrediction(Base):
    __tablename__ = "model_predictions"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    student_id: Mapped[str | None] = mapped_column(String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    model_name: Mapped[str] = mapped_column(String(80), nullable=False)
    prediction_source: Mapped[str] = mapped_column(String(48), nullable=False)  # dataset_ml | checkin_heuristic | nlp_tfidf
    predicted_label: Mapped[str] = mapped_column(String(80), nullable=False)
    probability: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    input_summary_json: Mapped[str] = mapped_column(Text, nullable=False, default="{}")
    explanation_json: Mapped[str] = mapped_column(Text, nullable=False, default="{}")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)


class MusicPreference(Base):
    __tablename__ = "music_preferences"

    student_id: Mapped[str] = mapped_column(String(36), ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    languages_json: Mapped[str] = mapped_column(Text, nullable=False, default='["Any"]')
    genres_json: Mapped[str] = mapped_column(Text, nullable=False, default='["Any"]')
    favorites_json: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False)


class VibesActivityLog(Base):
    __tablename__ = "vibes_activity_logs"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    student_id: Mapped[str] = mapped_column(String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    activity_type: Mapped[str] = mapped_column(String(64), nullable=False)  # breathing | mindfulness | focus | sleep | prompt | music
    title: Mapped[str] = mapped_column(String(160), nullable=False)
    duration_minutes: Mapped[int] = mapped_column(Integer, nullable=False, default=5)
    notes: Mapped[str] = mapped_column(Text, nullable=False, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)


class ChatConversation(Base):
    """Private student AI chat conversation. Never exposed to coordinators, admins, or other students."""
    __tablename__ = "chat_conversations"
    __table_args__ = (
        Index("ix_chat_conv_student_updated", "student_id", "updated_at"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    student_id: Mapped[str] = mapped_column(String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    title: Mapped[str] = mapped_column(String(160), nullable=False, default="New conversation")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False)

    messages: Mapped[list["ChatMessage"]] = relationship(
        back_populates="conversation",
        cascade="all, delete-orphan",
        order_by="ChatMessage.created_at",
    )


class ChatMessage(Base):
    __tablename__ = "chat_messages"
    __table_args__ = (
        Index("ix_chat_msg_conv_created", "conversation_id", "created_at"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    conversation_id: Mapped[str] = mapped_column(String(36), ForeignKey("chat_conversations.id", ondelete="CASCADE"), nullable=False)
    role: Mapped[str] = mapped_column(String(24), nullable=False)  # user | assistant
    content: Mapped[str] = mapped_column(Text, nullable=False)
    crisis_flagged: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    provider_used: Mapped[str] = mapped_column(String(64), nullable=False, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)

    conversation: Mapped["ChatConversation"] = relationship(back_populates="messages")
