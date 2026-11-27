"""Bounded, credential-redacted diagnostics for nested async failures."""

import os
import re
import traceback
from urllib.parse import urlsplit, unquote
from core.security import mask


def redact_error(text):
    for key in (
        "DATABASE_URL",
        "CHECKPOINT_DATABASE_URL",
        "REDIS_URL",
        "GROQ_API_KEY",
        "GITHUB_TOKEN",
        "GIGBID_SECRET",
        "OAUTH_ENCRYPTION_KEY",
        "REVIEWER_PASSWORD",
        "OLLAMA_API_KEY",
    ):
        value = os.getenv(key)
        if value:
            text = text.replace(value, "[REDACTED]")
            if key.endswith("URL"):
                try:
                    password = urlsplit(value).password
                    if password:
                        text = text.replace(password, "[REDACTED]").replace(unquote(password), "[REDACTED]")
                except ValueError:
                    pass
    text = re.sub(r"(?i)([a-z][a-z0-9+.-]*://)[^\s/@]+:[^\s/@]+@", r"\1[REDACTED]@", text)
    text = re.sub(r"(?i)Bearer\s+[A-Za-z0-9._~+/-]+=*", "Bearer [REDACTED]", text)
    return mask(text)


def error_summary(error):
    leaves = []
    seen = set()

    def visit(exc, depth=0):
        if id(exc) in seen or depth > 12 or len(leaves) >= 8:
            return
        seen.add(id(exc))
        leaves.extend(str(note) for note in getattr(exc, "__notes__", [])[:2])
        if isinstance(exc, BaseExceptionGroup):
            for child in exc.exceptions:
                visit(child, depth + 1)
        elif exc.__cause__ is not None:
            visit(exc.__cause__, depth + 1)
        else:
            leaves.append(f"{type(exc).__name__}: {str(exc) or 'No message'}")

    visit(error)
    return redact_error("; ".join(dict.fromkeys(leaves)) or type(error).__name__)[:1200]


def error_traceback(error):
    return redact_error("".join(traceback.format_exception(error)))[:16000]


def contains_error(error, kind):
    pending, seen = [error], set()
    while pending and len(seen) < 100:
        current = pending.pop()
        if id(current) in seen:
            continue
        seen.add(id(current))
        if isinstance(current, kind):
            return True
        if isinstance(current, BaseExceptionGroup):
            pending.extend(current.exceptions)
        if current.__cause__ is not None:
            pending.append(current.__cause__)
    return False
