from datetime import datetime, timezone
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field
from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from app.auth import require_role
from app.database import get_db
from app.models.wellbeing import ChatConversation, ChatMessage
from app.nlp import detect_crisis_language
from app.services.ai_chat import AIServiceError, generate_chat_reply, get_ai_status
from app.services.audit import log_activity

router = APIRouter(prefix="/api/chat", tags=["MindBridge AI Chat"])

CRISIS_SAFETY_CARD = {
    "message": (
        "It sounds like you may be carrying something very heavy or feeling unsafe right now. "
        "MindBridge AI is not a crisis service or a substitute for human care. Please reach out to "
        "a trusted person nearby and contact a 24/7 crisis helpline or emergency service immediately."
    ),
    "contacts": [
        {"label": "India National Emergency", "number": "112"},
        {"label": "Tele-MANAS (24/7 Mental Health Helpline, India)", "number": "14416"},
        {"label": "Tele-MANAS Toll-Free", "number": "1-800-891-4416"},
        {"label": "International Suicide & Crisis Lifeline (US/Global)", "number": "988"},
    ],
}


class ConversationCreateRequest(BaseModel):
    title: Optional[str] = Field(default="New conversation", max_length=160)


class MessageSendRequest(BaseModel):
    content: str = Field(min_length=1, max_length=4000)


def _serialize_message(m: ChatMessage) -> dict:
    return {
        "id": m.id,
        "role": m.role,
        "content": m.content,
        "crisis_flagged": m.crisis_flagged,
        "provider_used": m.provider_used,
        "safety_resources": CRISIS_SAFETY_CARD if m.crisis_flagged else None,
        "created_at": m.created_at.isoformat(),
    }


def _serialize_conversation(conv: ChatConversation, include_messages: bool = False) -> dict:
    data = {
        "id": conv.id,
        "title": conv.title,
        "created_at": conv.created_at.isoformat(),
        "updated_at": conv.updated_at.isoformat(),
        "message_count": len(conv.messages),
    }
    if include_messages:
        data["messages"] = [_serialize_message(m) for m in conv.messages]
    return data


@router.get("/status")
def chat_service_status(user: dict = Depends(require_role("student"))):
    return {
        **get_ai_status(),
        "disclaimer": (
            "MindBridge AI Chat is a supportive conversational companion, not a psychologist, doctor, "
            "or diagnostic tool. Your chat history stays private to your account."
        ),
    }


@router.get("/conversations")
def list_conversations(user: dict = Depends(require_role("student")), db: Session = Depends(get_db)):
    convs = db.scalars(
        select(ChatConversation)
        .where(ChatConversation.student_id == user["sub"])
        .order_by(desc(ChatConversation.updated_at))
        .limit(50)
    ).all()
    return {"conversations": [_serialize_conversation(c) for c in convs]}


@router.post("/conversations", status_code=201)
def create_conversation(
    data: ConversationCreateRequest,
    user: dict = Depends(require_role("student")),
    db: Session = Depends(get_db),
):
    conv = ChatConversation(
        student_id=user["sub"],
        title=(data.title or "New conversation").strip() or "New conversation",
    )
    db.add(conv)
    db.commit()
    db.refresh(conv)
    return {"conversation": _serialize_conversation(conv, include_messages=True)}


@router.get("/conversations/{conversation_id}")
def get_conversation(
    conversation_id: str,
    user: dict = Depends(require_role("student")),
    db: Session = Depends(get_db),
):
    conv = db.get(ChatConversation, conversation_id)
    if conv is None or conv.student_id != user["sub"]:
        raise HTTPException(status_code=404, detail="Conversation not found.")
    return {"conversation": _serialize_conversation(conv, include_messages=True)}


@router.delete("/conversations/{conversation_id}")
def delete_conversation(
    conversation_id: str,
    user: dict = Depends(require_role("student")),
    db: Session = Depends(get_db),
):
    conv = db.get(ChatConversation, conversation_id)
    if conv is None or conv.student_id != user["sub"]:
        raise HTTPException(status_code=404, detail="Conversation not found.")
    db.delete(conv)
    db.commit()
    return {"deleted": True, "id": conversation_id}


@router.delete("/conversations/{conversation_id}/messages")
def clear_conversation_messages(
    conversation_id: str,
    user: dict = Depends(require_role("student")),
    db: Session = Depends(get_db),
):
    conv = db.get(ChatConversation, conversation_id)
    if conv is None or conv.student_id != user["sub"]:
        raise HTTPException(status_code=404, detail="Conversation not found.")
    for msg in list(conv.messages):
        db.delete(msg)
    conv.title = "New conversation"
    conv.updated_at = datetime.now(timezone.utc)
    db.commit()
    return {"cleared": True, "id": conversation_id}


@router.post("/conversations/{conversation_id}/messages")
def send_chat_message(
    conversation_id: str,
    data: MessageSendRequest,
    user: dict = Depends(require_role("student")),
    db: Session = Depends(get_db),
):
    conv = db.get(ChatConversation, conversation_id)
    if conv is None or conv.student_id != user["sub"]:
        raise HTTPException(status_code=404, detail="Conversation not found.")

    clean_text = data.content.strip()
    if not clean_text:
        raise HTTPException(status_code=422, detail="Message cannot be empty.")

    crisis_detected = detect_crisis_language(clean_text)

    # Save student message first so they don't lose what they wrote
    user_msg = ChatMessage(
        conversation_id=conv.id,
        role="user",
        content=clean_text,
        crisis_flagged=crisis_detected,
    )
    db.add(user_msg)
    if conv.title == "New conversation" or not conv.messages:
        conv.title = (clean_text[:52] + "…") if len(clean_text) > 52 else clean_text
    conv.updated_at = datetime.now(timezone.utc)
    db.flush()

    ordered_msgs = db.scalars(
        select(ChatMessage)
        .where(ChatMessage.conversation_id == conv.id)
        .order_by(ChatMessage.created_at)
    ).all()
    history = [{"role": m.role, "content": m.content} for m in ordered_msgs]

    try:
        reply_text, provider_used = generate_chat_reply(history)
    except AIServiceError as exc:
        db.commit()
        db.refresh(user_msg)
        return JSONResponse(
            status_code=exc.status_code,
            content={
                "detail": str(exc),
                "service_unavailable": True,
                "user_message": _serialize_message(user_msg),
                "crisis_detected": crisis_detected,
                "safety_resources": CRISIS_SAFETY_CARD if crisis_detected else None,
            },
        )

    assistant_msg = ChatMessage(
        conversation_id=conv.id,
        role="assistant",
        content=reply_text,
        crisis_flagged=crisis_detected,
        provider_used=provider_used,
    )
    db.add(assistant_msg)
    conv.updated_at = datetime.now(timezone.utc)
    log_activity(
        db,
        user_id=user["sub"],
        actor_role="student",
        action="ai_chat_turn",
        target_type="chat_conversation",
        target_id=conv.id,
        details={"crisis_flagged": crisis_detected},
    )
    db.commit()
    db.refresh(user_msg)
    db.refresh(assistant_msg)

    return {
        "conversation_id": conv.id,
        "conversation_title": conv.title,
        "user_message": _serialize_message(user_msg),
        "assistant_message": _serialize_message(assistant_msg),
        "crisis_detected": crisis_detected,
        "safety_resources": CRISIS_SAFETY_CARD if crisis_detected else None,
    }
