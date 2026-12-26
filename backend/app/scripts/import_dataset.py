"""Repeatable, idempotent dataset import script for SQLite and PostgreSQL."""
from __future__ import annotations

import json
import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[2]
PROJECT_ROOT = BACKEND_DIR.parent
sys.path.insert(0, str(BACKEND_DIR))

from app.database import SessionLocal, init_db  # noqa: E402
from app.models import Dish, Restaurant  # noqa: E402
from app.services.dataset_loader import (  # noqa: E402
    find_dataset_dir,
    inspect_dataset,
    load_dataset_records,
)
from app.services.guardrails import detect_prompt_injection  # noqa: E402


def _to_bool(val) -> bool:
    if isinstance(val, bool):
        return val
    return str(val).strip().lower() in ("true", "1", "yes")


def _parse_allergens(val) -> list[str]:
    if isinstance(val, list):
        return [str(a).strip().lower() for a in val if str(a).strip()]
    if isinstance(val, str):
        return [a.strip().lower() for a in val.split(";") if a.strip()]
    return []


def import_dataset(force: bool = False, write_report: bool = True) -> dict:
    init_db()
    db = SessionLocal()
    try:
        existing_rest_ids = {row[0] for row in db.query(Restaurant.id).all()}
        existing_dish_ids = {row[0] for row in db.query(Dish.id).all()}

        if not force and len(existing_rest_ids) > 0 and len(existing_dish_ids) > 0:
            return {
                "status": "skipped_already_imported",
                "restaurants": len(existing_rest_ids),
                "dishes": len(existing_dish_ids),
            }

        ds_dir, restaurants, dishes, intents = load_dataset_records(find_dataset_dir(PROJECT_ROOT))

        if force:
            for r in restaurants:
                desc = str(r.get("description") or "")
                flagged, _ = detect_prompt_injection(desc)
                db.merge(
                    Restaurant(
                        id=str(r["id"]).strip(),
                        name=str(r["name"]).strip(),
                        city=str(r["city"]).strip(),
                        cuisine=str(r["cuisine"]).strip(),
                        description=desc,
                        has_injection_warning=flagged,
                        lat=float(r["lat"]) if r.get("lat") is not None else None,
                        lng=float(r["lng"]) if r.get("lng") is not None else None,
                        rating=float(r.get("rating") or 0.0),
                        open_hours=str(r.get("open_hours") or ""),
                        is_open=_to_bool(r.get("is_open", True)),
                        price_band=int(r.get("price_band") or 2),
                    )
                )
            db.flush()
            for d in dishes:
                allergens = _parse_allergens(d.get("allergens"))
                db.merge(
                    Dish(
                        id=str(d["id"]).strip(),
                        restaurant_id=str(d["restaurant_id"]).strip(),
                        name=str(d["name"]).strip(),
                        veg_type=str(d.get("veg_type") or "veg").strip().lower(),
                        jain_friendly=_to_bool(d.get("jain_friendly", False)),
                        spice_level=int(d.get("spice_level") or 0),
                        allergens_json=json.dumps(allergens),
                        allergen_info_present=len(allergens) > 0,
                        price=float(d["price"]),
                        prep_minutes=int(d.get("prep_minutes") or 15),
                        rating=float(d.get("rating") or 0.0),
                        is_available=True,
                    )
                )
        else:
            new_rests = []
            for r in restaurants:
                rid = str(r["id"]).strip()
                if rid in existing_rest_ids:
                    continue
                desc = str(r.get("description") or "")
                flagged, _ = detect_prompt_injection(desc)
                new_rests.append(
                    Restaurant(
                        id=rid,
                        name=str(r["name"]).strip(),
                        city=str(r["city"]).strip(),
                        cuisine=str(r["cuisine"]).strip(),
                        description=desc,
                        has_injection_warning=flagged,
                        lat=float(r["lat"]) if r.get("lat") is not None else None,
                        lng=float(r["lng"]) if r.get("lng") is not None else None,
                        rating=float(r.get("rating") or 0.0),
                        open_hours=str(r.get("open_hours") or ""),
                        is_open=_to_bool(r.get("is_open", True)),
                        price_band=int(r.get("price_band") or 2),
                    )
                )
            if new_rests:
                db.add_all(new_rests)
                db.flush()

            new_dishes = []
            for d in dishes:
                did = str(d["id"]).strip()
                if did in existing_dish_ids:
                    continue
                allergens = _parse_allergens(d.get("allergens"))
                new_dishes.append(
                    Dish(
                        id=did,
                        restaurant_id=str(d["restaurant_id"]).strip(),
                        name=str(d["name"]).strip(),
                        veg_type=str(d.get("veg_type") or "veg").strip().lower(),
                        jain_friendly=_to_bool(d.get("jain_friendly", False)),
                        spice_level=int(d.get("spice_level") or 0),
                        allergens_json=json.dumps(allergens),
                        allergen_info_present=len(allergens) > 0,
                        price=float(d["price"]),
                        prep_minutes=int(d.get("prep_minutes") or 15),
                        rating=float(d.get("rating") or 0.0),
                        is_available=True,
                    )
                )
            if new_dishes:
                db.add_all(new_dishes)

        db.commit()

        result = {
            "status": "imported",
            "restaurants_imported": db.query(Restaurant).count(),
            "dishes_imported": db.query(Dish).count(),
            "intents_found": len(intents),
        }

        # Persist inspection report next to DB when requested and filesystem is writable
        if write_report:
            try:
                report = inspect_dataset(ds_dir)
                report["import_status"] = result
                report_path = PROJECT_ROOT / "data" / "dataset_report.json"
                report_path.parent.mkdir(parents=True, exist_ok=True)
                report_path.write_text(json.dumps(report, indent=2), encoding="utf-8")
            except OSError:
                pass

        return result
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


if __name__ == "__main__":
    force_flag = "--force" in sys.argv
    result = import_dataset(force=force_flag)
    print(json.dumps(result, indent=2))
