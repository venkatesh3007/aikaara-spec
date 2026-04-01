"""Static source scanning helpers for verifier-enforced contracts."""
from __future__ import annotations

from pathlib import Path
import re

API_KEY_LITERAL_PATTERNS = [
    r"AKIA[0-9A-Z]{16}",
    r"\bsk-[A-Za-z0-9]{20,}",
    r"\bghp_[A-Za-z0-9]{36}",
    r"\bxoxb-[A-Za-z0-9\-]+",
    r"\bAIza[A-Za-z0-9_\-]{35}",
]

PASSWORD_LITERAL_PATTERNS = [
    r"(?:password|passwd|pwd)\s*=\s*['\"][^'\"]+['\"]",
]

TOKEN_LITERAL_PATTERNS = [
    r"(?:token|api_key|secret[_-]?key|access[_-]?token|auth[_-]?token)\s*=\s*['\"][^'\"]+['\"]",
]

PRIVATE_KEY_PATTERNS = [
    r"-----BEGIN (?:RSA |EC |OPENSSH |PGP |DSA )?PRIVATE KEY-----",
]


def scan_python_source(filepath: str) -> dict:
    source_text = Path(filepath).read_text()

    has_api_key_literal = any(re.search(p, source_text) for p in API_KEY_LITERAL_PATTERNS)
    has_password_literal = any(re.search(p, source_text, re.IGNORECASE) for p in PASSWORD_LITERAL_PATTERNS)
    has_token_literal = any(re.search(p, source_text, re.IGNORECASE) for p in TOKEN_LITERAL_PATTERNS)
    has_private_key_literal = any(re.search(p, source_text) for p in PRIVATE_KEY_PATTERNS)

    violation_count = sum(
        1
        for value in [
            has_api_key_literal,
            has_password_literal,
            has_token_literal,
            has_private_key_literal,
        ]
        if value
    )

    return {
        "source_text": source_text,
        "has_api_key_literal": has_api_key_literal,
        "has_password_literal": has_password_literal,
        "has_token_literal": has_token_literal,
        "has_private_key_literal": has_private_key_literal,
        "violation_count": violation_count,
        "is_safe": violation_count == 0,
    }
