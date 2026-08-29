from __future__ import annotations

from pathlib import Path
from typing import Any

import chromadb

from atlas.domain import Chunk
from atlas.embeddings import EmbeddingProvider


class VectorStore:
    """Chroma persistence with embeddings kept behind a provider boundary."""

    def __init__(self, path: Path, collection_name: str, embeddings: EmbeddingProvider) -> None:
        path.mkdir(parents=True, exist_ok=True)
        self.embeddings = embeddings
        self.client = chromadb.PersistentClient(path=str(path))
        self.collection = self.client.get_or_create_collection(
            name=collection_name,
            metadata={"hnsw:space": "cosine"},
        )

    def upsert(self, chunks: list[Chunk]) -> None:
        if not chunks:
            return
        texts = [chunk.text for chunk in chunks]
        vectors = self.embeddings.embed_documents(texts)
        self.collection.upsert(
            ids=[chunk.chunk_id for chunk in chunks],
            documents=texts,
            embeddings=vectors,
            metadatas=[chunk.metadata() for chunk in chunks],
        )

    def semantic_query(self, query: str, n_results: int) -> list[dict[str, Any]]:
        if self.collection.count() == 0:
            return []
        response = self.collection.query(
            query_embeddings=[self.embeddings.embed_query(query)],
            n_results=min(n_results, self.collection.count()),
            include=["documents", "metadatas", "distances"],
        )
        return [
            {
                "id": chunk_id,
                "text": text,
                "metadata": metadata,
                "distance": distance,
            }
            for chunk_id, text, metadata, distance in zip(
                response["ids"][0],
                response["documents"][0],
                response["metadatas"][0],
                response["distances"][0],
                strict=True,
            )
        ]

    def all_chunks(self) -> list[dict[str, Any]]:
        if self.collection.count() == 0:
            return []
        response = self.collection.get(include=["documents", "metadatas"])
        return [
            {"id": chunk_id, "text": text, "metadata": metadata}
            for chunk_id, text, metadata in zip(
                response["ids"], response["documents"], response["metadatas"], strict=True
            )
        ]

    def count(self) -> int:
        return self.collection.count()
