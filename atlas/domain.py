from __future__ import annotations

from dataclasses import dataclass, field
from datetime import UTC, datetime
from enum import IntEnum
from pathlib import Path
from typing import Any


class Classification(IntEnum):
    PUBLIC = 0
    INTERNAL = 1
    CONFIDENTIAL = 2
    RESTRICTED = 3

    @property
    def label(self) -> str:
        return self.name.title()

    @classmethod
    def from_value(cls, value: str | int | Classification) -> Classification:
        if isinstance(value, cls):
            return value
        if isinstance(value, int):
            return cls(value)
        return cls[str(value).strip().upper()]


@dataclass(frozen=True)
class UserContext:
    user_id: str
    display_name: str
    department: str
    clearance: Classification = Classification.INTERNAL
    is_admin: bool = False

    def can_access(self, department: str, classification: Classification | int | str) -> bool:
        level = Classification.from_value(classification)
        if self.is_admin:
            return True
        if level > self.clearance:
            return False
        return department.lower() in {"company", "all", self.department.lower()}


@dataclass(frozen=True)
class ParsedPage:
    page_number: int
    text: str


@dataclass(frozen=True)
class DocumentInput:
    path: Path
    title: str
    department: str
    classification: Classification
    version: str = "1.0"
    effective_date: str = ""
    source_type: str = "policy"


@dataclass(frozen=True)
class Chunk:
    chunk_id: str
    document_id: str
    text: str
    title: str
    page_number: int
    department: str
    classification: Classification
    version: str
    effective_date: str
    source_path: str
    prompt_injection_flag: bool = False

    def metadata(self) -> dict[str, Any]:
        return {
            "document_id": self.document_id,
            "title": self.title,
            "page_number": self.page_number,
            "department": self.department,
            "classification": int(self.classification),
            "classification_label": self.classification.label,
            "version": self.version,
            "effective_date": self.effective_date,
            "source_path": self.source_path,
            "prompt_injection_flag": self.prompt_injection_flag,
        }


@dataclass(frozen=True)
class Evidence:
    chunk_id: str
    document_id: str
    title: str
    page_number: int
    text: str
    score: float
    semantic_score: float
    lexical_score: float
    query_coverage: float
    classification: Classification
    version: str = ""
    effective_date: str = ""

    @property
    def citation(self) -> str:
        return f"{self.title}, p. {self.page_number}"


@dataclass
class Answer:
    question: str
    text: str
    evidence: list[Evidence]
    confidence: float
    abstained: bool
    mode: str
    latency_ms: int
    audit_id: str = ""
    created_at: datetime = field(default_factory=lambda: datetime.now(UTC))
