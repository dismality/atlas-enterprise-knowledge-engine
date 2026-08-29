from pathlib import Path

from atlas.config import Settings


def test_documented_atlas_environment_names_are_supported(monkeypatch) -> None:
    monkeypatch.setenv("ATLAS_DATA_DIR", "custom-atlas-data")
    monkeypatch.setenv("ATLAS_USE_OPENAI", "false")
    monkeypatch.setenv("ATLAS_MIN_QUERY_COVERAGE", "0.55")

    settings = Settings()

    assert settings.data_dir == Path("custom-atlas-data")
    assert settings.use_openai is False
    assert settings.min_query_coverage == 0.55
