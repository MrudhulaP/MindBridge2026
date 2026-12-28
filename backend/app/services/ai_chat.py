"""
MindBridge AI Chat Service
Configurable conversational AI integration (Gemini / OpenAI / OpenAI-compatible).
Privacy-preserving: sends no PII (name, email, USN, or clinical records) to external providers.
Safety-first: non-diagnostic academic support assistant with server-side crisis detection.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import httpx

from app.core.config import settings

SYSTEM_PROMPT = """You are MindBridge AI, a friendly, empathetic, and non-judgmental student well-being and study companion for higher education students.

Your role and style:
- Speak naturally, warmly, and in clear, simple language.
- Help students talk through academic stress, exam preparation, time management, motivation, college adjustment, loneliness, relationships, personal challenges, productivity, study planning, and everyday questions.
- Offer practical, realistic suggestions (such as breaking tasks into 25-minute blocks, gentle breathing pauses, reaching out to peers or campus mentors, or setting boundaries) when appropriate.
- Keep responses concise, supportive, and easy to read.

Strict safety and boundary rules:
- You are NOT a psychologist, psychiatrist, doctor, therapist, or diagnostic system.
- NEVER diagnose any mental-health condition or claim to replace a qualified counsellor.
- NEVER pretend to continuously monitor the student or claim that a human counsellor is watching this chat in real time.
- When a student mentions persistent distress, emotional overwhelm, or situations needing deeper care, gently encourage connecting with a campus counsellor, trusted person, or support service.
- If a student expresses self-harm, suicidal thoughts, or immediate danger, respond with deep care, clearly state you are an AI assistant who cannot handle emergencies, and urge them to contact emergency services (112) or a 24/7 helpline (Tele-MANAS 14416 / 1-800-891-4416 in India, or 988 internationally) or a trusted person nearby right away."""


class AIServiceError(Exception):
    def __init__(self, message: str, status_code: int = 503):
        super().__init__(message)
        self.status_code = status_code


@dataclass
class AIProviderConfig:
    provider: str  # gemini | openai | openai_compatible | unconfigured
    model: str
    api_key: str
    base_url: str = ""


def resolve_ai_config() -> AIProviderConfig:
    pref = settings.ai_provider
    model_override = settings.ai_model

    if pref in {"gemini", "google"} or (pref == "auto" and settings.gemini_api_key):
        if settings.gemini_api_key:
            return AIProviderConfig(
                provider="gemini",
                model=model_override or "gemini-2.5-flash",
                api_key=settings.gemini_api_key,
            )

    if pref == "openai" or (pref == "auto" and settings.openai_api_key):
        if settings.openai_api_key:
            return AIProviderConfig(
                provider="openai",
                model=model_override or "gpt-4o-mini",
                api_key=settings.openai_api_key,
                base_url=settings.ai_base_url or "https://api.openai.com/v1",
            )

    if pref == "openai_compatible" or (pref == "auto" and settings.ai_api_key and settings.ai_base_url):
        if settings.ai_api_key:
            return AIProviderConfig(
                provider="openai_compatible",
                model=model_override or "gpt-4o-mini",
                api_key=settings.ai_api_key,
                base_url=settings.ai_base_url or "https://api.openai.com/v1",
            )

    return AIProviderConfig(provider="unconfigured", model="", api_key="")


def get_ai_status() -> dict[str, Any]:
    cfg = resolve_ai_config()
    return {
        "configured": cfg.provider != "unconfigured",
        "provider": cfg.provider,
        "model": cfg.model or None,
    }


def _call_gemini(cfg: AIProviderConfig, history: list[dict[str, str]]) -> str:
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{cfg.model}:generateContent"
    contents = [
        {
            "role": "model" if msg["role"] == "assistant" else "user",
            "parts": [{"text": msg["content"]}],
        }
        for msg in history
    ]
    payload = {
        "systemInstruction": {"parts": [{"text": SYSTEM_PROMPT}]},
        "contents": contents,
        "generationConfig": {
            "temperature": 0.7,
            "maxOutputTokens": 900,
        },
    }
    try:
        with httpx.Client(timeout=25.0) as client:
            resp = client.post(url, params={"key": cfg.api_key}, json=payload)
    except httpx.HTTPError as exc:
        raise AIServiceError(f"Unable to reach Gemini AI service: {exc}") from exc

    if resp.status_code >= 400:
        detail = "AI service returned an error."
        try:
            err_body = resp.json()
            detail = err_body.get("error", {}).get("message") or detail
        except ValueError:
            pass
        raise AIServiceError(f"AI service unavailable ({resp.status_code}): {detail}")

    data = resp.json()
    candidates = data.get("candidates") or []
    if not candidates:
        raise AIServiceError("AI service returned an empty response. Please try rephrasing your message.")
    parts = candidates[0].get("content", {}).get("parts") or []
    text = "".join(p.get("text", "") for p in parts).strip()
    if not text:
        raise AIServiceError("AI service returned no text content.")
    return text


def _call_openai_compatible(cfg: AIProviderConfig, history: list[dict[str, str]]) -> str:
    base = cfg.base_url.rstrip("/")
    url = f"{base}/chat/completions"
    messages = [{"role": "system", "content": SYSTEM_PROMPT}] + [
        {"role": "assistant" if m["role"] == "assistant" else "user", "content": m["content"]}
        for m in history
    ]
    payload = {
        "model": cfg.model,
        "messages": messages,
        "temperature": 0.7,
        "max_tokens": 900,
    }
    headers = {
        "Authorization": f"Bearer {cfg.api_key}",
        "Content-Type": "application/json",
    }
    try:
        with httpx.Client(timeout=25.0) as client:
            resp = client.post(url, headers=headers, json=payload)
    except httpx.HTTPError as exc:
        raise AIServiceError(f"Unable to reach AI provider: {exc}") from exc

    if resp.status_code >= 400:
        detail = "AI service returned an error."
        try:
            err_body = resp.json()
            detail = err_body.get("error", {}).get("message") or detail
        except ValueError:
            pass
        raise AIServiceError(f"AI service unavailable ({resp.status_code}): {detail}")

    data = resp.json()
    choices = data.get("choices") or []
    if not choices:
        raise AIServiceError("AI service returned no completion choices.")
    text = (choices[0].get("message", {}).get("content") or "").strip()
    if not text:
        raise AIServiceError("AI service returned an empty response.")
    return text


def generate_chat_reply(history: list[dict[str, str]]) -> tuple[str, str]:
    """
    Sends sanitized conversation history (role + content only, no PII) to the
    configured conversational AI provider. Raises AIServiceError if unconfigured
    or unreachable so callers never return fake static replies.
    Returns (reply_text, provider_label).
    """
    cfg = resolve_ai_config()
    if cfg.provider == "unconfigured":
        raise AIServiceError(
            "MindBridge AI Chat is not configured yet. Set GEMINI_API_KEY or OPENAI_API_KEY in the backend environment variables."
        )

    trimmed_history = history[-16:]
    if cfg.provider == "gemini":
        return _call_gemini(cfg, trimmed_history), f"gemini:{cfg.model}"
    return _call_openai_compatible(cfg, trimmed_history), f"{cfg.provider}:{cfg.model}"
