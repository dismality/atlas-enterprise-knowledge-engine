from __future__ import annotations

from pathlib import Path

from pydantic import AliasChoices, Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Runtime settings; secrets are read from the environment, never source control."""

    model_config = SettingsConfigDict(env_file=".env", extra="ignore", populate_by_name=True)

    data_dir: Path = Field(
        default=Path(".atlas"), validation_alias=AliasChoices("ATLAS_DATA_DIR", "DATA_DIR")
    )
    collection_name: str = "atlas_knowledge"
    use_openai: bool = Field(
        default=False, validation_alias=AliasChoices("ATLAS_USE_OPENAI", "USE_OPENAI")
    )
    openai_api_key: str | None = None
    openai_chat_model: str = "gpt-5-mini"
    openai_embedding_model: str = "text-embedding-3-small"
    embedding_dimensions: int = 384
    chunk_size: int = 900
    chunk_overlap: int = 140
    retrieval_candidates: int = 18
    top_k: int = 5
    min_grounding_score: float = Field(
        default=0.24,
        validation_alias=AliasChoices("ATLAS_MIN_GROUNDING_SCORE", "MIN_GROUNDING_SCORE"),
    )
    min_query_coverage: float = Field(
        default=0.45,
        validation_alias=AliasChoices("ATLAS_MIN_QUERY_COVERAGE", "MIN_QUERY_COVERAGE"),
    )

    @property
    def chroma_dir(self) -> Path:
        return self.data_dir / "chroma"

    @property
    def registry_path(self) -> Path:
        return self.data_dir / "atlas.sqlite3"

    @property
    def live_model_enabled(self) -> bool:
        return bool(self.use_openai and self.openai_api_key)

    def ensure_directories(self) -> None:
        self.data_dir.mkdir(parents=True, exist_ok=True)
        self.chroma_dir.mkdir(parents=True, exist_ok=True)
