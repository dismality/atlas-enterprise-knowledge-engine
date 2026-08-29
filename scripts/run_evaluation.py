from __future__ import annotations

import json
from pathlib import Path

from atlas.config import Settings
from atlas.evaluation import evaluation_rows, load_evaluation_set, run_evaluation
from atlas.service import KnowledgeService

ROOT = Path(__file__).resolve().parents[1]


def main() -> None:
    service = KnowledgeService(Settings())
    cases = load_evaluation_set(ROOT / "sample_data" / "evaluation_set.json")
    metrics, results = run_evaluation(service, cases)
    print(json.dumps({"metrics": metrics, "results": evaluation_rows(results)}, indent=2))


if __name__ == "__main__":
    main()
