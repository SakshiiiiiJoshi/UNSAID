"""Privacy-preserving structured JSON logging for UNSAID.

Hard privacy rules:
- Never log conversation messages, prompts, model replies, check-in notes, or memory text.
- Redact API keys, bearer tokens, and sensitive structured extra fields automatically.
- Correlate request logs via request_id ContextVar.
"""

from __future__ import annotations

from contextvars import ContextVar
from datetime import datetime, timezone
import json
import logging
import re

request_id_var: ContextVar[str | None] = ContextVar("request_id", default=None)

_SECRET_PATTERNS = [
    (re.compile(r"Bearer\s+[A-Za-z0-9._\-]+", re.IGNORECASE), "Bearer [REDACTED]"),
    (re.compile(r"\bgsk_[A-Za-z0-9_\-]{10,}"), "[REDACTED_GROQ_KEY]"),
    (re.compile(r"\bnvapi-[A-Za-z0-9_\-]{10,}"), "[REDACTED_NVIDIA_KEY]"),
    (re.compile(r"\bAIza[A-Za-z0-9_\-]{10,}"), "[REDACTED_GOOGLE_KEY]"),
    (re.compile(r"\bAQ\.[A-Za-z0-9_\-]{10,}"), "[REDACTED_GEMINI_KEY]"),
    (re.compile(r"(api[_-]?key\s*[=:]\s*)[^\s,;\"']+", re.IGNORECASE), r"\1[REDACTED]"),
]

_SENSITIVE_EXTRA_KEYS = {
    "message", "prompt", "reply", "content", "note", "encrypted_data",
    "encrypted_category", "password", "hashed_password", "token",
    "access_token", "secret", "secret_key", "api_key", "authorization",
    "conversation_history", "user_message", "system_prompt",
    "recovery_key", "passphrase", "private_key", "dek", "plaintext",
    "selected_memories", "selected_memory_context", "checkin_note",
}

_STANDARD_RECORD_ATTRS = set(logging.LogRecord("", 0, "", 0, "", (), None).__dict__.keys()) | {
    "message",
    "asctime",
}


def redact_secrets(text: str) -> str:
    """Scrub known API key and bearer token patterns from log text."""
    scrubbed = text
    for pattern, replacement in _SECRET_PATTERNS:
        scrubbed = pattern.sub(replacement, scrubbed)
    return scrubbed


def sanitize_structured_data(data: dict) -> dict:
    """Redact sensitive keys and secret patterns from structured log dictionaries."""
    clean: dict = {}
    for key, value in data.items():
        if key.lower() in _SENSITIVE_EXTRA_KEYS:
            clean[key] = "[REDACTED]"
        elif isinstance(value, dict):
            clean[key] = sanitize_structured_data(value)
        elif isinstance(value, str):
            clean[key] = redact_secrets(value)
        else:
            clean[key] = value
    return clean


class SecretRedactingFilter(logging.Filter):
    """Logging filter that strips secret tokens and sensitive extra keys."""

    def filter(self, record: logging.LogRecord) -> bool:
        if isinstance(record.msg, str):
            record.msg = redact_secrets(record.msg)
        if record.args:
            if isinstance(record.args, tuple):
                record.args = tuple(
                    redact_secrets(arg) if isinstance(arg, str) else arg
                    for arg in record.args
                )
            elif isinstance(record.args, dict):
                record.args = sanitize_structured_data(record.args)
        for key in list(record.__dict__.keys()):
            if key not in _STANDARD_RECORD_ATTRS:
                if key.lower() in _SENSITIVE_EXTRA_KEYS:
                    record.__dict__[key] = "[REDACTED]"
                elif isinstance(record.__dict__[key], str):
                    record.__dict__[key] = redact_secrets(record.__dict__[key])
                elif isinstance(record.__dict__[key], dict):
                    record.__dict__[key] = sanitize_structured_data(record.__dict__[key])
        if not hasattr(record, "request_id"):
            record.request_id = request_id_var.get()
        return True


class JsonStructuredFormatter(logging.Formatter):
    """Emit single-line JSON structured logs without exposing private content."""

    def format(self, record: logging.LogRecord) -> str:
        payload: dict = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "message": redact_secrets(record.getMessage()),
        }
        req_id = getattr(record, "request_id", None) or request_id_var.get()
        if req_id:
            payload["request_id"] = req_id

        extra = {
            k: v
            for k, v in record.__dict__.items()
            if k not in _STANDARD_RECORD_ATTRS and k != "request_id"
        }
        if extra:
            payload["context"] = sanitize_structured_data(extra)

        if record.exc_info:
            payload["exception"] = redact_secrets(self.formatException(record.exc_info))
        return json.dumps(payload, default=str)


def configure_logging(level: int = logging.INFO, *, json_format: bool = True) -> None:
    """Configure root logger with secret redaction and optional JSON formatting."""
    root = logging.getLogger()
    if not root.handlers:
        handler = logging.StreamHandler()
        root.addHandler(handler)
    root.setLevel(level)

    formatter: logging.Formatter = (
        JsonStructuredFormatter()
        if json_format
        else logging.Formatter("%(asctime)s | %(levelname)s | %(name)s | %(message)s")
    )
    for handler in root.handlers:
        handler.setFormatter(formatter)
        if not any(isinstance(f, SecretRedactingFilter) for f in handler.filters):
            handler.addFilter(SecretRedactingFilter())


def get_logger(name: str) -> logging.Logger:
    """Return a module logger protected by SecretRedactingFilter."""
    logger = logging.getLogger(name)
    if not any(isinstance(f, SecretRedactingFilter) for f in logger.filters):
        logger.addFilter(SecretRedactingFilter())
    return logger
