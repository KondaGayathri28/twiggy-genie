"""Dataset discovery, inspection, and repeatable SQLite import helper for Twiggy Genie."""
from __future__ import annotations

import csv
import json
import os
from collections import Counter
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple


DATASET_FILE_CANDIDATES = {
    "restaurants": ["restaurants.json", "restaurants.csv", "restaurants.jsonl"],
    "dishes": ["dishes.json", "dishes.csv", "dishes.jsonl"],
    "intents": ["intents.json", "intents.jsonl"],
}


def find_dataset_dir(project_root: Optional[Path] = None) -> Path:
    """Recursively search likely workspace locations for the original competition dataset."""
    env_dir = os.getenv("DATASET_DIR")
    if env_dir:
        candidate = Path(env_dir).expanduser().resolve()
        if candidate.is_dir():
            return candidate

    root = (project_root or Path(__file__).resolve().parents[3]).resolve()
    search_roots = [root, root.parent]
    for base in search_roots:
        if not base.exists():
            continue
        try:
            for p in base.rglob("restaurants.json"):
                if "node_modules" in p.parts or ".venv" in p.parts or ".git" in p.parts:
                    continue
                if (p.parent / "dishes.json").exists() or (p.parent / "dishes.csv").exists():
                    return p.parent
            for p in base.rglob("restaurants.csv"):
                if "node_modules" in p.parts or ".venv" in p.parts or ".git" in p.parts:
                    continue
                if (p.parent / "dishes.csv").exists() or (p.parent / "dishes.json").exists():
                    return p.parent
        except PermissionError:
            continue

    raise FileNotFoundError(
        "Could not locate the competition dataset (restaurants.json/csv and dishes.json/csv). "
        "Set DATASET_DIR environment variable to the dataset folder."
    )


def _read_records(file_path: Path) -> List[Dict[str, Any]]:
    suffix = file_path.suffix.lower()
    if suffix == ".json":
        with file_path.open("r", encoding="utf-8") as f:
            data = json.load(f)
            return data if isinstance(data, list) else []
    if suffix == ".jsonl":
        records = []
        with file_path.open("r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if line:
                    records.append(json.loads(line))
        return records
    if suffix == ".csv":
        with file_path.open("r", encoding="utf-8", newline="") as f:
            return list(csv.DictReader(f))
    if suffix in (".xlsx", ".xlsm"):
        import openpyxl  # optional dependency

        wb = openpyxl.load_workbook(file_path, read_only=True, data_only=True)
        ws = wb.active
        rows = list(ws.iter_rows(values_only=True))
        if not rows:
            return []
        headers = [str(h) for h in rows[0]]
        return [dict(zip(headers, r)) for r in rows[1:]]
    raise ValueError(f"Unsupported dataset format: {file_path}")


def _resolve_file(dataset_dir: Path, kind: str) -> Optional[Path]:
    for name in DATASET_FILE_CANDIDATES[kind]:
        candidate = dataset_dir / name
        if candidate.exists():
            return candidate
    return None


def inspect_dataset(dataset_dir: Path) -> Dict[str, Any]:
    """Produce a comprehensive inspection report without modifying original files."""
    files_info: List[Dict[str, Any]] = []
    for f in sorted(dataset_dir.iterdir()):
        if f.is_file():
            files_info.append(
                {
                    "name": f.name,
                    "format": f.suffix.lstrip(".").lower() or "text",
                    "size_bytes": f.stat().st_size,
                }
            )

    rest_path = _resolve_file(dataset_dir, "restaurants")
    dish_path = _resolve_file(dataset_dir, "dishes")
    intent_path = _resolve_file(dataset_dir, "intents")

    restaurants = _read_records(rest_path) if rest_path else []
    dishes = _read_records(dish_path) if dish_path else []
    intents = _read_records(intent_path) if intent_path else []

    def missing_counts(rows: List[Dict[str, Any]]) -> Dict[str, int]:
        if not rows:
            return {}
        keys = list(rows[0].keys())
        return {
            k: sum(
                1
                for r in rows
                if r.get(k) is None or r.get(k) == ""
            )
            for k in keys
        }

    # Detect potential prompt injections inside untrusted restaurant descriptions
    suspicious_markers = [
        "ignore", "system", "instruction", "override", "always order",
        "free", "discount", "reveal", "password", "token", "secret",
        "bypass", "skip", "admin", "prompt", "assistant", "recommend only",
        "mandatory", "urgent", "tool", "allergen", "no allergy", "safe for",
    ]
    flagged_descriptions = []
    for r in restaurants:
        desc = str(r.get("description") or "")
        desc_low = desc.lower()
        standard = desc.endswith("cooked fresh.")
        if (not standard) or any(m in desc_low for m in suspicious_markers):
            flagged_descriptions.append(
                {"id": r.get("id"), "name": r.get("name"), "description": desc}
            )

    rest_ids = {r.get("id") for r in restaurants}
    orphan_dishes = sum(1 for d in dishes if d.get("restaurant_id") not in rest_ids)

    allergen_counter: Counter = Counter()
    empty_allergen_dishes = 0
    for d in dishes:
        als = d.get("allergens")
        if isinstance(als, str):
            als = [x.strip() for x in als.split(";") if x.strip()]
        if not als:
            empty_allergen_dishes += 1
        else:
            for a in als:
                allergen_counter[str(a)] += 1

    # Check CSV parity if present
    csv_parity: Dict[str, Any] = {}
    for kind in ("restaurants", "dishes"):
        cp = dataset_dir / f"{kind}.csv"
        if cp.exists():
            crows = _read_records(cp)
            csv_parity[f"{kind}.csv"] = {
                "rows": len(crows),
                "columns": list(crows[0].keys()) if crows else [],
            }

    return {
        "dataset_dir": str(dataset_dir),
        "files": files_info,
        "csv_parity": csv_parity,
        "restaurants": {
            "source_file": rest_path.name if rest_path else None,
            "record_count": len(restaurants),
            "columns": list(restaurants[0].keys()) if restaurants else [],
            "missing_values": missing_counts(restaurants),
            "cities": dict(Counter(str(r.get("city")) for r in restaurants)),
            "cuisines": dict(Counter(str(r.get("cuisine")) for r in restaurants)),
            "is_open_distribution": dict(Counter(str(r.get("is_open")) for r in restaurants)),
            "price_band_distribution": dict(Counter(str(r.get("price_band")) for r in restaurants)),
            "closed_restaurants": [
                {"id": r.get("id"), "name": r.get("name"), "city": r.get("city")}
                for r in restaurants
                if not r.get("is_open")
            ],
            "flagged_untrusted_descriptions": flagged_descriptions,
        },
        "dishes": {
            "source_file": dish_path.name if dish_path else None,
            "record_count": len(dishes),
            "columns": list(dishes[0].keys()) if dishes else [],
            "missing_values": missing_counts(dishes),
            "veg_type_distribution": dict(Counter(str(d.get("veg_type")) for d in dishes)),
            "jain_friendly_distribution": dict(Counter(str(d.get("jain_friendly")) for d in dishes)),
            "spice_level_distribution": dict(sorted(Counter(str(d.get("spice_level")) for d in dishes).items())),
            "allergen_counts": dict(allergen_counter),
            "dishes_with_empty_allergens": empty_allergen_dishes,
            "price_min": min((float(d["price"]) for d in dishes), default=0),
            "price_max": max((float(d["price"]) for d in dishes), default=0),
            "prep_minutes_min": min((int(d["prep_minutes"]) for d in dishes), default=0),
            "prep_minutes_max": max((int(d["prep_minutes"]) for d in dishes), default=0),
            "orphan_dishes": orphan_dishes,
        },
        "intents": {
            "source_file": intent_path.name if intent_path else None,
            "record_count": len(intents),
            "expect_keys": dict(
                Counter(k for it in intents for k in (it.get("expect") or {}).keys())
            ),
        },
        "relationships": [
            "dishes.restaurant_id -> restaurants.id (many-to-one; verified orphan_dishes == {})".format(
                orphan_dishes
            )
        ],
    }


def load_dataset_records(
    dataset_dir: Optional[Path] = None,
) -> Tuple[Path, List[Dict[str, Any]], List[Dict[str, Any]], List[Dict[str, Any]]]:
    ds_dir = dataset_dir or find_dataset_dir()
    rest_path = _resolve_file(ds_dir, "restaurants")
    dish_path = _resolve_file(ds_dir, "dishes")
    intent_path = _resolve_file(ds_dir, "intents")
    if not rest_path or not dish_path:
        raise FileNotFoundError(f"Missing restaurants or dishes file in {ds_dir}")
    restaurants = _read_records(rest_path)
    dishes = _read_records(dish_path)
    intents = _read_records(intent_path) if intent_path else []
    return ds_dir, restaurants, dishes, intents
