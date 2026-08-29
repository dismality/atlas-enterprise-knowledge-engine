from __future__ import annotations

import math
import re
from collections import Counter
from typing import Any

from atlas.domain import Classification, Evidence, UserContext
from atlas.vector_store import VectorStore

TOKEN_PATTERN = re.compile(r"[a-z0-9][a-z0-9_-]+", re.I)
STOPWORDS = {
    "a",
    "an",
    "and",
    "are",
    "as",
    "at",
    "be",
    "by",
    "can",
    "company",
    "does",
    "for",
    "from",
    "how",
    "i",
    "in",
    "is",
    "it",
    "of",
    "on",
    "or",
    "provide",
    "the",
    "to",
    "what",
    "when",
    "where",
    "which",
    "who",
    "with",
}


def _normalize_token(token: str) -> str:
    if token.startswith("quotat") or token == "quotes":
        return "quote"
    if token.startswith("requir"):
        return "require"
    if len(token) > 4 and token.endswith("ies"):
        return f"{token[:-3]}y"
    if len(token) > 4 and token.endswith("s") and not token.endswith("ss"):
        return token[:-1]
    return token


def tokenize(text: str) -> list[str]:
    return [
        _normalize_token(token)
        for token in TOKEN_PATTERN.findall(text.lower())
        if token not in STOPWORDS
    ]


def _bm25_scores(query: str, records: list[dict[str, Any]]) -> dict[str, float]:
    if not records:
        return {}
    query_terms = tokenize(query)
    corpus_tokens = [tokenize(record["text"]) for record in records]
    average_length = sum(map(len, corpus_tokens)) / len(corpus_tokens) or 1
    document_frequency = Counter(
        term for tokens in corpus_tokens for term in set(tokens) if term in query_terms
    )
    scores: dict[str, float] = {}
    k1, b = 1.5, 0.75
    total = len(records)
    for record, tokens in zip(records, corpus_tokens, strict=True):
        frequencies = Counter(tokens)
        score = 0.0
        for term in query_terms:
            frequency = frequencies[term]
            if not frequency:
                continue
            doc_frequency = document_frequency[term]
            idf = math.log(1 + (total - doc_frequency + 0.5) / (doc_frequency + 0.5))
            denominator = frequency + k1 * (1 - b + b * len(tokens) / average_length)
            score += idf * frequency * (k1 + 1) / denominator
        scores[record["id"]] = score
    highest = max(scores.values(), default=0) or 1
    return {key: value / highest for key, value in scores.items()}


class HybridRetriever:
    """Fuses semantic and lexical signals, then enforces access at retrieval time."""

    def __init__(self, store: VectorStore, candidate_count: int = 18) -> None:
        self.store = store
        self.candidate_count = candidate_count

    @staticmethod
    def _allowed(record: dict[str, Any], user: UserContext) -> bool:
        metadata = record["metadata"]
        return not bool(metadata.get("prompt_injection_flag")) and user.can_access(
            metadata["department"], metadata["classification"]
        )

    def retrieve(self, query: str, user: UserContext, top_k: int = 5) -> list[Evidence]:
        query_terms = set(tokenize(query))
        semantic_records = self.store.semantic_query(query, self.candidate_count)
        semantic_records = [record for record in semantic_records if self._allowed(record, user)]
        all_accessible = [
            record for record in self.store.all_chunks() if self._allowed(record, user)
        ]
        lexical_scores = _bm25_scores(query, all_accessible)

        by_id = {record["id"]: record for record in all_accessible}
        semantic_scores: dict[str, float] = {}
        for record in semantic_records:
            semantic_scores[record["id"]] = max(0.0, min(1.0, 1.0 - record["distance"]))
            by_id[record["id"]] = record

        candidate_ids = set(semantic_scores)
        candidate_ids.update(
            key
            for key, _ in sorted(lexical_scores.items(), key=lambda item: item[1], reverse=True)[
                : self.candidate_count
            ]
        )

        evidence: list[Evidence] = []
        for chunk_id in candidate_ids:
            record = by_id[chunk_id]
            metadata = record["metadata"]
            semantic = semantic_scores.get(chunk_id, 0.0)
            lexical = lexical_scores.get(chunk_id, 0.0)
            chunk_terms = set(tokenize(record["text"]))
            coverage = len(query_terms.intersection(chunk_terms)) / (len(query_terms) or 1)
            hybrid = 0.5 * semantic + 0.25 * lexical + 0.25 * coverage
            evidence.append(
                Evidence(
                    chunk_id=chunk_id,
                    document_id=metadata["document_id"],
                    title=metadata["title"],
                    page_number=int(metadata["page_number"]),
                    text=record["text"],
                    score=hybrid,
                    semantic_score=semantic,
                    lexical_score=lexical,
                    query_coverage=coverage,
                    classification=Classification(int(metadata["classification"])),
                    version=str(metadata.get("version", "")),
                    effective_date=str(metadata.get("effective_date", "")),
                )
            )
        return sorted(evidence, key=lambda item: item.score, reverse=True)[:top_k]
