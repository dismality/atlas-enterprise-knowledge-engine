from __future__ import annotations

import json
from pathlib import Path

from atlas.config import Settings
from atlas.domain import Classification, DocumentInput
from atlas.service import KnowledgeService

ROOT = Path(__file__).resolve().parents[1]


def main() -> None:
    service = KnowledgeService(Settings())
    manifest = json.loads((ROOT / "sample_data" / "manifest.json").read_text(encoding="utf-8"))
    for item in manifest:
        source = ROOT / "sample_data" / item.pop("file")
        item["classification"] = Classification.from_value(item["classification"])
        result = service.ingest(DocumentInput(path=source, **item))
        print(f"Indexed {source.name}: {result['chunks']} chunks")


if __name__ == "__main__":
    main()
