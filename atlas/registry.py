from __future__ import annotations

import json
import sqlite3
import uuid
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from atlas.domain import Answer, DocumentInput


class Registry:
    """SQLite-backed governance metadata, audits, and user feedback."""

    def __init__(self, path: Path) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        self.path = path
        self._initialize()

    def _connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self.path)
        connection.row_factory = sqlite3.Row
        return connection

    def _initialize(self) -> None:
        with self._connect() as connection:
            connection.executescript(
                """
                CREATE TABLE IF NOT EXISTS documents (
                    document_id TEXT PRIMARY KEY,
                    title TEXT NOT NULL,
                    department TEXT NOT NULL,
                    classification TEXT NOT NULL,
                    version TEXT NOT NULL,
                    effective_date TEXT,
                    source_type TEXT NOT NULL,
                    source_path TEXT NOT NULL,
                    chunk_count INTEGER NOT NULL,
                    findings_json TEXT NOT NULL,
                    indexed_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS audits (
                    audit_id TEXT PRIMARY KEY,
                    user_key TEXT NOT NULL,
                    department TEXT NOT NULL,
                    clearance TEXT NOT NULL,
                    question TEXT NOT NULL,
                    answer TEXT NOT NULL,
                    abstained INTEGER NOT NULL,
                    confidence REAL NOT NULL,
                    mode TEXT NOT NULL,
                    latency_ms INTEGER NOT NULL,
                    evidence_json TEXT NOT NULL,
                    created_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS feedback (
                    feedback_id TEXT PRIMARY KEY,
                    audit_id TEXT NOT NULL,
                    rating INTEGER NOT NULL,
                    note TEXT,
                    created_at TEXT NOT NULL,
                    FOREIGN KEY(audit_id) REFERENCES audits(audit_id)
                );
                """
            )

    def register_document(
        self,
        document_id: str,
        document: DocumentInput,
        chunk_count: int,
        findings: dict[str, int],
    ) -> None:
        with self._connect() as connection:
            connection.execute(
                """
                INSERT OR REPLACE INTO documents (
                    document_id, title, department, classification, version,
                    effective_date, source_type, source_path, chunk_count,
                    findings_json, indexed_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    document_id,
                    document.title,
                    document.department,
                    document.classification.label,
                    document.version,
                    document.effective_date,
                    document.source_type,
                    str(document.path),
                    chunk_count,
                    json.dumps(findings, sort_keys=True),
                    datetime.now(UTC).isoformat(),
                ),
            )

    def list_documents(self) -> list[dict[str, Any]]:
        with self._connect() as connection:
            rows = connection.execute("SELECT * FROM documents ORDER BY indexed_at DESC").fetchall()
        documents = [dict(row) for row in rows]
        for document in documents:
            document["findings"] = json.loads(document.pop("findings_json"))
        return documents

    def record_answer(
        self,
        answer: Answer,
        *,
        user_key: str,
        department: str,
        clearance: str,
    ) -> str:
        audit_id = f"aud_{uuid.uuid4().hex[:14]}"
        evidence = [
            {
                "document_id": item.document_id,
                "title": item.title,
                "page": item.page_number,
                "chunk_id": item.chunk_id,
                "score": round(item.score, 4),
            }
            for item in answer.evidence
        ]
        with self._connect() as connection:
            connection.execute(
                """
                INSERT INTO audits (
                    audit_id, user_key, department, clearance, question, answer,
                    abstained, confidence, mode, latency_ms, evidence_json, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    audit_id,
                    user_key,
                    department,
                    clearance,
                    answer.question,
                    answer.text,
                    int(answer.abstained),
                    answer.confidence,
                    answer.mode,
                    answer.latency_ms,
                    json.dumps(evidence),
                    answer.created_at.isoformat(),
                ),
            )
        return audit_id

    def add_feedback(self, audit_id: str, rating: int, note: str = "") -> None:
        with self._connect() as connection:
            connection.execute(
                "INSERT INTO feedback VALUES (?, ?, ?, ?, ?)",
                (
                    f"fb_{uuid.uuid4().hex[:14]}",
                    audit_id,
                    rating,
                    note,
                    datetime.now(UTC).isoformat(),
                ),
            )

    def recent_audits(self, limit: int = 50) -> list[dict[str, Any]]:
        with self._connect() as connection:
            rows = connection.execute(
                "SELECT * FROM audits ORDER BY created_at DESC LIMIT ?", (limit,)
            ).fetchall()
        audits = [dict(row) for row in rows]
        for audit in audits:
            audit["evidence"] = json.loads(audit.pop("evidence_json"))
        return audits

    def metrics(self) -> dict[str, float | int]:
        with self._connect() as connection:
            document_count = connection.execute("SELECT COUNT(*) FROM documents").fetchone()[0]
            chunk_count = connection.execute(
                "SELECT COALESCE(SUM(chunk_count), 0) FROM documents"
            ).fetchone()[0]
            answer_row = connection.execute(
                """
                SELECT COUNT(*), COALESCE(AVG(confidence), 0),
                       COALESCE(AVG(latency_ms), 0), COALESCE(SUM(abstained), 0)
                FROM audits
                """
            ).fetchone()
        total_answers = answer_row[0]
        return {
            "documents": document_count,
            "chunks": chunk_count,
            "answers": total_answers,
            "average_confidence": round(answer_row[1], 3),
            "average_latency_ms": round(answer_row[2]),
            "abstention_rate": round(answer_row[3] / total_answers, 3) if total_answers else 0,
        }
