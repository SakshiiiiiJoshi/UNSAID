"""Privacy-preserving logging configuration for UNSAID.

Hard privacy rules:
- Never log conversation messages, prompts, model replies, or memory text.
- Redact API keys or bearer tokens if they ever appear in exception strings.
"""

import logging
import re

_SECRET_PATTERNS = [
    (re.compile(r"Bearer\s+[A-Za-z0-9._\-]+", re.IGNORECASE), "Bearer [REDACTED]"),
    (re.compile(r"\bgsk_[A-Za-z0-9_\-]{10,}"), "[REDACTED_GROQ_KEY]"),
    (re.compile(r"\bnvapi-[A-Za-z0-9_\-]{10,}"), "[REDACTED_NVIDIA_KEY]"),
    (re.compile(r"\bAIza[A-Za-z0-9_\-]{10,}"), "[REDACTED_GOOGLE_KEY]"),
    (re.compile(r"\bAQ\.[A-Za-z0-9_\-]{10,}"), "[REDACTED_GEMINI_KEY]"),
    (re.compile(r"(api[_-]?key\s*[=:]\s*)[^\s,;\"']+", re.IGNORECASE), r"\1[REDACTED]"),
]


def redact_secrets(text: str) -> str:
    """Scrub known API key and bearer token patterns from log text."""
    scrubbed = text
    for pattern, replacement in _SECRET_PATTERNS:
        scrubbed = pattern.sub(replacement, scrubbed)
    return scrubbed


class SecretRedactingFilter(logging.Filter):
    """Logging filter that strips secret-like tokens before formatting."""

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
                record.args = {
                    k: redact_secrets(v) if isinstance(v, str) else v
                    for k, v in record.args.items()
                }
        return True


def configure_logging(level: int = logging.INFO) -> None:
    """Configure root logger with secret redaction."""
    root = logging.getLogger()
    if not root.handlers:
        handler = logging.StreamHandler()
        handler.setFormatter(
            logging.Formatter("%(asctime)s | %(levelname)s | %(name)s | %(message)s")
        )
        root.addHandler(handler)
    root.setLevel(level)
    for handler in root.handlers:
        if not any(isinstance(f, SecretRedactingFilter) for f in handler.filters):
            handler.addFilter(SecretRedactingFilter())


def get_logger(name: str) -> logging.Logger:
    """Return a module logger protected by SecretRedactingFilter."""
    logger = logging.getLogger(name)
    if not any(isinstance(f, SecretRedactingFilter) for f in logger.filters):
        logger.addFilter(SecretRedactingFilter())
    return logger
