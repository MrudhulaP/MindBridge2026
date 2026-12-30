"""
MindBridge AI Chat Service
Official Google Gemini SDK integration (primary) with OpenAI fallback.
Privacy-preserving: sends no PII (name, email, USN, or clinical records) to external providers.
Safety-first: non-diagnostic academic support assistant with server-side crisis detection.
"""
from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import Any

import httpx
import openai
from google import genai
from google.genai import errors as genai_errors
from google.genai import types as genai_types

from app.core.config import settings

logger = logging.getLogger(__name__)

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


def resolve_ai_configs() -> list[AIProviderConfig]:
    """Return ordered list of configured AI providers (Gemini primary, OpenAI fallback)."""
    pref = settings.ai_provider
    model_override = settings.ai_model
    configs: list[AIProviderConfig] = []

    gemini_cfg = None
    if settings.gemini_api_key:
        gemini_cfg = AIProviderConfig(
            provider="gemini",
            model=settings.gemini_model or model_override or "gemini-2.5-flash",
            api_key=settings.gemini_api_key,
        )

    openai_cfg = None
    if settings.openai_api_key:
        openai_cfg = AIProviderConfig(
            provider="openai",
            model=settings.openai_model or model_override or "gpt-4o-mini",
            api_key=settings.openai_api_key,
            base_url=settings.ai_base_url or "https://api.openai.com/v1",
        )

    compat_cfg = None
    if settings.ai_api_key and settings.ai_base_url:
        compat_cfg = AIProviderConfig(
            provider="openai_compatible",
            model=model_override or "gpt-4o-mini",
            api_key=settings.ai_api_key,
            base_url=settings.ai_base_url,
        )

    if pref in {"gemini", "google"}:
        if gemini_cfg:
            configs.append(gemini_cfg)
    elif pref == "openai":
        if openai_cfg:
            configs.append(openai_cfg)
    elif pref == "openai_compatible":
        if compat_cfg:
            configs.append(compat_cfg)
    else:
        # auto: Gemini primary, OpenAI fallback, then OpenAI-compatible if configured
        if gemini_cfg:
            configs.append(gemini_cfg)
        if openai_cfg:
            configs.append(openai_cfg)
        if compat_cfg:
            configs.append(compat_cfg)

    return configs


def resolve_ai_config() -> AIProviderConfig:
    configs = resolve_ai_configs()
    if configs:
        return configs[0]
    return AIProviderConfig(provider="unconfigured", model="", api_key="")


def get_ai_status() -> dict[str, Any]:
    configs = resolve_ai_configs()
    if not configs:
        return {
            "configured": False,
            "provider": "unconfigured",
            "model": None,
            "fallback_provider": None,
        }
    primary = configs[0]
    fallback = configs[1].provider if len(configs) > 1 else None
    return {
        "configured": True,
        "provider": primary.provider,
        "model": primary.model or None,
        "fallback_provider": fallback,
    }


def _call_gemini(cfg: AIProviderConfig, history: list[dict[str, str]]) -> str:
    timeout_ms = int(settings.ai_timeout_seconds * 1000)
    contents = [
        genai_types.Content(
            role="model" if msg["role"] == "assistant" else "user",
            parts=[genai_types.Part.from_text(text=msg["content"])],
        )
        for msg in history
    ]
    try:
        client = genai.Client(
            api_key=cfg.api_key,
            http_options=genai_types.HttpOptions(timeout=timeout_ms),
        )
        response = client.models.generate_content(
            model=cfg.model,
            contents=contents,
            config=genai_types.GenerateContentConfig(
                system_instruction=SYSTEM_PROMPT,
                temperature=0.7,
                max_output_tokens=900,
            ),
        )
    except (TimeoutError, httpx.TimeoutException) as exc:
        raise AIServiceError("Gemini AI request timed out. Please try again.", status_code=504) from exc
    except genai_errors.APIError as exc:
        status = getattr(exc, "code", None)
        detail = getattr(exc, "message", None) or str(exc)
        raise AIServiceError(f"Gemini AI service unavailable ({status or 'error'}): {detail}", status_code=503) from exc
    except Exception as exc:
        raise AIServiceError(f"Unable to reach Gemini AI service: {exc}", status_code=503) from exc

    text = (getattr(response, "text", None) or "").strip()
    if not text:
        candidates = getattr(response, "candidates", None) or []
        if candidates:
            parts = getattr(getattr(candidates[0], "content", None), "parts", None) or []
            text = "".join(getattr(p, "text", "") or "" for p in parts).strip()
    if not text:
        raise AIServiceError("Gemini AI returned an empty response. Please try rephrasing your message.", status_code=503)
    return text


def _call_openai_compatible(cfg: AIProviderConfig, history: list[dict[str, str]]) -> str:
    messages = [{"role": "system", "content": SYSTEM_PROMPT}] + [
        {"role": "assistant" if m["role"] == "assistant" else "user", "content": m["content"]}
        for m in history
    ]
    try:
        client = openai.OpenAI(
            api_key=cfg.api_key,
            base_url=cfg.base_url or None,
            timeout=settings.ai_timeout_seconds,
            max_retries=1,
        )
        completion = client.chat.completions.create(
            model=cfg.model,
            messages=messages,
            temperature=0.7,
            max_tokens=900,
        )
    except openai.APITimeoutError as exc:
        raise AIServiceError("AI provider request timed out. Please try again.", status_code=504) from exc
    except openai.APIStatusError as exc:
        raise AIServiceError(f"AI service unavailable ({exc.status_code}): {exc.message}", status_code=503) from exc
    except openai.OpenAIError as exc:
        raise AIServiceError(f"Unable to reach AI provider: {exc}", status_code=503) from exc
    except Exception as exc:
        raise AIServiceError(f"Unable to reach AI provider: {exc}", status_code=503) from exc

    choices = getattr(completion, "choices", None) or []
    if not choices:
        raise AIServiceError("AI service returned no completion choices.", status_code=503)
    text = (getattr(getattr(choices[0], "message", None), "content", None) or "").strip()
    if not text:
        raise AIServiceError("AI service returned an empty response.", status_code=503)
    return text


def generate_chat_reply(history: list[dict[str, str]]) -> tuple[str, str]:
    """
    Sends sanitized conversation history (role + content only, no PII) to the
    configured conversational AI provider (Gemini primary, OpenAI fallback).
    Raises AIServiceError if unconfigured or unreachable so callers never return fake static replies.
    Returns (reply_text, provider_label).
    """
    configs = resolve_ai_configs()
    if not configs:
        raise AIServiceError(
            "MindBridge AI Chat is not configured yet. Set GEMINI_API_KEY or OPENAI_API_KEY in backend/.env.",
            status_code=503,
        )

    trimmed_history = history[-16:]
    last_error: AIServiceError | None = None
    for idx, cfg in enumerate(configs):
        try:
            if cfg.provider == "gemini":
                return _call_gemini(cfg, trimmed_history), f"gemini:{cfg.model}"
            return _call_openai_compatible(cfg, trimmed_history), f"{cfg.provider}:{cfg.model}"
        except AIServiceError as exc:
            last_error = exc
            if idx < len(configs) - 1:
                logger.warning("Primary AI provider %s failed (%s); falling back to %s.", cfg.provider, exc, configs[idx + 1].provider)

    assert last_error is not None
    raise last_error
