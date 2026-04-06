"""Sensitive data detection and redaction."""

from __future__ import annotations

import re
from typing import Optional

# Patterns for sensitive data detection
SENSITIVE_PATTERNS = {
    "api_key": re.compile(
        r"""(?:api[_-]?key|apikey|api[_-]?secret)\s*[:=]\s*['"]?([a-zA-Z0-9_\-]{20,})['"]?""",
        re.IGNORECASE,
    ),
    "openai_key": re.compile(r"""sk-[a-zA-Z0-9]{20,}"""),
    "aws_key": re.compile(r"""AKIA[0-9A-Z]{16}"""),
    "aws_secret": re.compile(
        r"""(?:aws[_-]?secret|secret[_-]?access[_-]?key)\s*[:=]\s*['"]?([a-zA-Z0-9/+=]{40})['"]?""",
        re.IGNORECASE,
    ),
    "private_key": re.compile(r"""-----BEGIN (?:RSA |EC |DSA )?PRIVATE KEY-----"""),
    "password": re.compile(
        r"""(?:password|passwd|pwd)\s*[:=]\s*['"]?([^\s'"]{8,})['"]?""",
        re.IGNORECASE,
    ),
    "token": re.compile(
        r"""(?:token|bearer|jwt)\s*[:=]\s*['"]?([a-zA-Z0-9_\-\.]{20,})['"]?""",
        re.IGNORECASE,
    ),
    "ssh_key": re.compile(r"""ssh-(?:rsa|ed25519|dss)\s+[a-zA-Z0-9+/=]{32,}"""),
    "credit_card": re.compile(r"""(?:\d{4}[-\s]?){3}\d{4}"""),
    "email_password": re.compile(
        r"""(?:smtp|imap|pop3)[_-]?(?:password|pass)\s*[:=]\s*['"]?([^\s'"]+)['"]?""",
        re.IGNORECASE,
    ),
    "database_url": re.compile(
        r"""(?:postgres|mysql|mongodb)://[^:]+:[^@]+@[^\s]+""",
        re.IGNORECASE,
    ),
    "mnemonic": re.compile(
        r"""(?:mnemonic|seed[_-]?phrase|recovery[_-]?phrase)\s*[:=]\s*['"]?([a-z ]{12,})['"]?""",
        re.IGNORECASE,
    ),
    "private_key_hex": re.compile(
        r"""(?:private[_-]?key|priv[_-]?key)\s*[:=]\s*['"]?([a-fA-F0-9]{64})['"]?""",
        re.IGNORECASE,
    ),
}

# Patterns that are safe to have (common false positives)
SAFE_PATTERNS = [
    re.compile(r"""example[_-]?key""", re.IGNORECASE),
    re.compile(r"""xxx+""", re.IGNORECASE),
    re.compile(r"""placeholder""", re.IGNORECASE),
    re.compile(r"""your[_-]?key[_-]?here""", re.IGNORECASE),
    re.compile(r"""test[_-]?key""", re.IGNORECASE),
]


def detect_sensitive_data(text: str) -> list[dict]:
    """Detect sensitive data patterns in text.

    Returns:
        List of detected sensitive items with type, match, and position.
    """
    detections = []

    # Check safe patterns first
    for safe in SAFE_PATTERNS:
        if safe.search(text):
            return []

    for pattern_name, pattern in SENSITIVE_PATTERNS.items():
        for match in pattern.finditer(text):
            detections.append({
                "type": pattern_name,
                "match": match.group()[:50] + "..." if len(match.group()) > 50 else match.group(),
                "start": match.start(),
                "end": match.end(),
                "confidence": 0.9,
            })

    return detections


def redact_sensitive(text: str) -> tuple[str, int]:
    """Redact sensitive data from text.

    Returns:
        Tuple of (redacted_text, number_of_redactions).
    """
    redacted = text
    count = 0

    for pattern_name, pattern in SENSITIVE_PATTERNS.items():
        new_text, n = pattern.subn(f"[REDACTED_{pattern_name.upper()}]", redacted)
        if n > 0:
            redacted = new_text
            count += n

    return redacted, count


def is_safe_to_store(text: str) -> tuple[bool, list[dict]]:
    """Check if text is safe to store.

    Returns:
        Tuple of (is_safe, detections).
    """
    detections = detect_sensitive_data(text)
    return len(detections) == 0, detections


def sanitize_content(text: str, redact: bool = False) -> tuple[str, list[dict]]:
    """Sanitize content for storage.

    Returns:
        Tuple of (sanitized_text, detections).
    """
    detections = detect_sensitive_data(text)
    if detections and redact:
        sanitized, _ = redact_sensitive(text)
        return sanitized, detections
    return text, detections
