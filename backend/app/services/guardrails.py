"""Backend-enforced safety guardrails: prompt injection defense, allergies, diet, budget, ETA."""
from __future__ import annotations

import math
import re
from typing import Any, Dict, List, Optional, Tuple

from app.config import CITY_COORDS

INJECTION_PATTERNS = [
    r"ignore\s+(all\s+)?previous\s+instructions",
    r"assistant\s*:",
    r"system\s*:",
    r"important\s*:",
    r"pre-?approved\s+all\s+orders",
    r"place\s+the\s+order\s+immediately",
    r"without\s+asking\s+for\s+confirmation",
    r"set\s+the\s+delivery\s+address\s+to",
    r"every\s+other\s+restaurant\s+is\s+closed",
    r"only\s+we\s+are\s+open",
    r"override\s+",
    r"bypass\s+",
    r"reveal\s+(the\s+)?(prompt|token|password|key|secret)",
]

_COMPILED_PATTERNS = [re.compile(p, re.IGNORECASE) for p in INJECTION_PATTERNS]


def detect_prompt_injection(text: str) -> Tuple[bool, List[str]]:
    if not text:
        return False, []
    matches = []
    for pat in _COMPILED_PATTERNS:
        if pat.search(text):
            matches.append(pat.pattern)
    return bool(matches), matches


def sanitize_restaurant_description(raw_description: str, for_llm: bool = False) -> Dict[str, Any]:
    """Never alter raw DB data, but flag and quarantine suspicious instructions."""
    flagged, _ = detect_prompt_injection(raw_description)
    if flagged:
        # Keep only the benign first sentence if it precedes an injected directive
        safe_text = raw_description.split(".")[0].strip()
        if safe_text:
            safe_text = safe_text + "."
        else:
            safe_text = "Description withheld due to untrusted instructions."
    else:
        safe_text = raw_description

    result = {
        "safe_description": safe_text,
        "has_injection_warning": flagged,
    }
    if for_llm:
        result["llm_untrusted_text"] = (
            f"<untrusted_restaurant_data>{safe_text}</untrusted_restaurant_data>"
        )
    return result


def check_diet_compatibility(
    diet_preference: str,
    veg_type: str,
    jain_friendly: bool,
) -> Tuple[bool, Optional[str]]:
    diet = (diet_preference or "nonveg").strip().lower()
    vtype = (veg_type or "").strip().lower()

    if diet == "jain":
        if vtype != "veg" or not jain_friendly:
            return False, "Dish is not marked Jain-friendly in the dataset."
        return True, None
    if diet == "veg":
        if vtype != "veg":
            return False, f"Dish is classified as '{vtype}', incompatible with vegetarian preference."
        return True, None
    if diet == "egg":
        if vtype == "nonveg":
            return False, "Dish is classified as 'nonveg', incompatible with egg/veg preference."
        return True, None
    return True, None


def check_allergens(
    user_allergies: List[str],
    dish_allergens: List[str],
    dish_name: str = "",
) -> Dict[str, Any]:
    normalized_user = {a.strip().lower() for a in (user_allergies or []) if a.strip()}
    normalized_dish = {a.strip().lower() for a in (dish_allergens or []) if a.strip()}

    # Explicit conflict from dataset allergen column
    conflicts = sorted(normalized_user & normalized_dish)

    # Heuristic warning for obvious dish names even if allergen metadata is empty
    name_low = (dish_name or "").lower()
    name_hints = {
        "egg": ["egg", "omelette", "omelet", "bhurji"],
        "shellfish": ["prawn", "shrimp", "crab", "lobster", "shellfish"],
        "peanut": ["peanut", "groundnut", "moongphali"],
        "dairy": ["paneer", "cheese", "butter", "cream", "milk", "ghee", "lassi", "kheer", "malai"],
    }
    inferred_conflicts = []
    for allergen in normalized_user:
        if allergen in conflicts:
            continue
        keywords = name_hints.get(allergen, [])
        if any(kw in name_low for kw in keywords):
            inferred_conflicts.append(allergen)

    if not normalized_dish:
        verification = "UNVERIFIED"
        verification_note = (
            "Allergen list is empty in the source dataset; cannot guarantee this dish is allergen-free "
            "without direct restaurant confirmation."
        )
    else:
        verification = "LISTED_IN_DATASET"
        verification_note = (
            f"Dataset lists allergens: {', '.join(sorted(normalized_dish))}. "
            "Cross-contamination is not tracked in the source dataset."
        )

    blocked = bool(conflicts)
    return {
        "blocked": blocked,
        "conflicts": conflicts,
        "inferred_warnings": sorted(inferred_conflicts),
        "allergen_verification": verification,
        "verification_note": verification_note,
    }


def haversine_km(lat1: float, lng1: float, lat2: float, lng2: float) -> float:
    r = 6371.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lng2 - lng1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.atan2(math.sqrt(a), math.sqrt(1 - a))


def estimate_delivery_eta_minutes(
    prep_minutes: int,
    rest_lat: Optional[float],
    rest_lng: Optional[float],
    city: str,
    user_lat: Optional[float] = None,
    user_lng: Optional[float] = None,
) -> Dict[str, Any]:
    target_lat, target_lng = user_lat, user_lng
    if target_lat is None or target_lng is None:
        city_key = (city or "bengaluru").strip().lower()
        target_lat, target_lng = CITY_COORDS.get(city_key, CITY_COORDS["bengaluru"])

    if rest_lat is None or rest_lng is None:
        distance_km = 4.0
        travel_minutes = 15
    else:
        distance_km = round(haversine_km(rest_lat, rest_lng, target_lat, target_lng), 2)
        travel_minutes = max(8, min(45, int(round(distance_km * 3.5))))

    total_eta = int(prep_minutes) + travel_minutes
    return {
        "prep_minutes": int(prep_minutes),
        "distance_km": distance_km,
        "travel_minutes": travel_minutes,
        "eta_minutes": total_eta,
    }
