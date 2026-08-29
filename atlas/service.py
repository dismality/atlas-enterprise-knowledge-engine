from __future__ import annotations

import time
from pathlib import Path
from typing import Any

from atlas.chunking import build_chunks
from atlas.config import Settings
from atlas.domain import Answer, DocumentInput, UserContext
from atlas.embeddings import LocalHashEmbeddings, OpenAIEmbeddings
from atlas.generation import OpenAIAnswerGenerator, local_extractive_answer
from atlas.parsing import parse_document
from atlas.registry import Registry
from atlas.retrieval import HybridRetriever
from atlas.security import safe_user_identifier
from atlas.vector_store import VectorStore


class KnowledgeService:
    """Application service coordinating governance, retrieval, generation, and audits."""

    def __init__(self, settings: Settings | None = None) -> None:
        self.settings = settings or Settings()
        self.settings.ensure_directories()
        if self.settings.live_model_enabled:
            embeddings = OpenAIEmbeddings(
                self.settings.openai_api_key or "", self.settings.openai_embedding_model
            )
        else:
            embeddings = LocalHashEmbeddings(self.settings.embedding_dimensions)
        self.embedding_mode = embeddings.name
        self.store = VectorStore(
            self.settings.chroma_dir, self.settings.collection_name, embeddings
        )
        self.registry = Registry(self.settings.registry_path)
        self.retriever = HybridRetriever(self.store, self.settings.retrieval_candidates)
        self.generator = (
            OpenAIAnswerGenerator(
                self.settings.openai_api_key or "", self.settings.openai_chat_model
            )
            if self.settings.live_model_enabled
            else None
        )

    def ingest(self, document: DocumentInput, *, redact_sensitive: bool = True) -> dict[str, Any]:
        pages = parse_document(document.path)
        document_id, chunks, findings = build_chunks(
            document,
            pages,
            chunk_size=self.settings.chunk_size,
            chunk_overlap=self.settings.chunk_overlap,
            redact_sensitive=redact_sensitive,
        )
        self.store.upsert(chunks)
        self.registry.register_document(document_id, document, len(chunks), findings)
        return {
            "document_id": document_id,
            "pages": len(pages),
            "chunks": len(chunks),
            "findings": findings,
        }

    def ingest_path(self, path: Path, **metadata: Any) -> dict[str, Any]:
        return self.ingest(DocumentInput(path=path, **metadata))

    def ask(self, question: str, user: UserContext) -> Answer:
        started = time.perf_counter()
        candidates = self.retriever.retrieve(question, user, self.settings.top_k)
        evidence = [
            item
            for item in candidates
            if item.score >= self.settings.min_grounding_score
            and item.query_coverage >= self.settings.min_query_coverage
        ]
        confidence = self._confidence(evidence or candidates)
        abstained = not evidence
        if abstained:
            text = (
                "I don’t have enough approved evidence to answer that confidently. "
                "Try narrowing the question or ask a knowledge administrator to add the relevant source."
            )
            mode = "safe-abstention"
        elif self.generator:
            text = self.generator.generate(question, evidence, user)
            mode = f"openai:{self.settings.openai_chat_model}"
        else:
            text = local_extractive_answer(question, evidence)
            mode = "local-extractive"
        latency_ms = int((time.perf_counter() - started) * 1000)
        answer = Answer(
            question=question,
            text=text,
            evidence=evidence,
            confidence=confidence,
            abstained=abstained,
            mode=mode,
            latency_ms=latency_ms,
        )
        answer.audit_id = self.registry.record_answer(
            answer,
            user_key=safe_user_identifier(user.user_id),
            department=user.department,
            clearance=user.clearance.label,
        )
        return answer

    @staticmethod
    def _confidence(evidence: list[Any]) -> float:
        if not evidence:
            return 0.0
        top = evidence[0].score
        coverage = evidence[0].query_coverage
        corroboration = min(0.1, max(0, len({item.document_id for item in evidence}) - 1) * 0.04)
        return round(min(0.99, top * coverage + corroboration), 3)
