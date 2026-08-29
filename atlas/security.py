from __future__ import annotations

import re
from dataclasses import dataclass

PROMPT_INJECTION_PATTERNS = (
    r"ignore\s+(all\s+)?previous\s+instructions",
    r"reveal\s+(the\s+)?system\s+prompt",
    r"you\s+are\s+now\s+an?\s+",
    r"developer\s+message",
    r"bypass\s+(the\s+)?security",
)

SENSITIVE_PATTERNS = {
    "email": re.compile(r"\b[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}\b", re.I),
    "us_ssn": re.compile(r"\b\d{3}-\d{2}-\d{4}\b"),
    "credit_card": re.compile(r"\b(?:\d[ -]*?){13,19}\b"),
}


@dataclass(frozen=True)
class ScanResult:
    text: str
    findings: dict[str, int]
    prompt_injection_flag: bool

    @property
    def sensitive_count(self) -> int:
        return sum(self.findings.values())


def scan_text(text: str, redact: bool = True) -> ScanResult:
    """Detect common sensitive values and untrusted instructions before indexing."""

    findings: dict[str, int] = {}
    cleaned = text
    for label, pattern in SENSITIVE_PATTERNS.items():
        matches = pattern.findall(cleaned)
        findings[label] = len(matches)
        if redact and matches:
            cleaned = pattern.sub(f"[REDACTED_{label.upper()}]", cleaned)

    injection = any(re.search(pattern, text, re.I) for pattern in PROMPT_INJECTION_PATTERNS)
    return ScanResult(cleaned, findings, injection)


def safe_user_identifier(user_id: str) -> str:
    """Return a short stable pseudonym suitable for API safety identifiers and audits."""

    import hashlib

    return hashlib.sha256(user_id.encode("utf-8")).hexdigest()[:32]
