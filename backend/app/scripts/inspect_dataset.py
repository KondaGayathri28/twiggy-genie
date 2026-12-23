"""CLI helper to inspect the competition dataset and write data/dataset_report.json."""
from __future__ import annotations

import json
import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[2]
PROJECT_ROOT = BACKEND_DIR.parent
sys.path.insert(0, str(BACKEND_DIR))

from app.services.dataset_loader import find_dataset_dir, inspect_dataset  # noqa: E402


def main() -> None:
    ds_dir = find_dataset_dir(PROJECT_ROOT)
    report = inspect_dataset(ds_dir)
    out_dir = PROJECT_ROOT / "data"
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / "dataset_report.json"
    out_path.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(f"Dataset dir: {ds_dir}")
    print(f"Report written to: {out_path}")
    print(f"Restaurants: {report['restaurants']['record_count']}")
    print(f"Dishes: {report['dishes']['record_count']}")
    print(f"Intents: {report['intents']['record_count']}")
    print(f"Closed restaurants: {len(report['restaurants']['closed_restaurants'])}")
    print(f"Flagged descriptions: {len(report['restaurants']['flagged_untrusted_descriptions'])}")
    for item in report["restaurants"]["flagged_untrusted_descriptions"]:
        print(f"  - {item['id']} ({item['name']}): {item['description']}")


if __name__ == "__main__":
    main()
