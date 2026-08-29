from __future__ import annotations

import json
import time
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

from atlas.domain import Classification, UserContext
from atlas.service import KnowledgeService


@dataclass(frozen=True)
class EvaluationResult:
    question: str
    passed: bool
    retrieval_hit: bool
    abstention_correct: bool
    keyword_coverage: float
    latency_ms: int
    confidence: float
    details: str


def load_evaluation_set(path: Path) -> list[dict[str, Any]]:
    return json.loads(path.read_text(encoding="utf-8"))


def run_evaluation(
    service: KnowledgeService, cases: list[dict[str, Any]]
) -> tuple[dict[str, float], list[EvaluationResult]]:
    results: list[EvaluationResult] = []
    for case in cases:
        user_data = case.get("user", {})
        user = UserContext(
            user_id=f"eval-{user_data.get('department', 'company')}",
            display_name="Evaluation runner",
            department=user_data.get("department", "company"),
            clearance=Classification.from_value(user_data.get("clearance", "internal")),
        )
        started = time.perf_counter()
        answer = service.ask(case["question"], user)
        latency = int((time.perf_counter() - started) * 1000)
        expected_document = case.get("expected_document", "")
        retrieval_hit = not expected_document or any(
            expected_document.lower() in item.title.lower() for item in answer.evidence
        )
        abstention_correct = answer.abstained == bool(case.get("must_abstain", False))
        expected_terms = [term.lower() for term in case.get("expected_terms", [])]
        keyword_coverage = (
            sum(term in answer.text.lower() for term in expected_terms) / len(expected_terms)
            if expected_terms
            else 1.0
        )
        passed = retrieval_hit and abstention_correct and keyword_coverage >= 0.5
        results.append(
            EvaluationResult(
                question=case["question"],
                passed=passed,
                retrieval_hit=retrieval_hit,
                abstention_correct=abstention_correct,
                keyword_coverage=round(keyword_coverage, 3),
                latency_ms=latency,
                confidence=answer.confidence,
                details="; ".join(item.citation for item in answer.evidence) or "Abstained",
            )
        )
    count = len(results) or 1
    metrics = {
        "pass_rate": sum(item.passed for item in results) / count,
        "retrieval_hit_rate": sum(item.retrieval_hit for item in results) / count,
        "abstention_accuracy": sum(item.abstention_correct for item in results) / count,
        "average_keyword_coverage": sum(item.keyword_coverage for item in results) / count,
        "average_latency_ms": sum(item.latency_ms for item in results) / count,
    }
    return metrics, results


def evaluation_rows(results: list[EvaluationResult]) -> list[dict[str, Any]]:
    return [asdict(result) for result in results]
