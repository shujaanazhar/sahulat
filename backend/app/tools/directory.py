"""In-memory provider directory loaded from mock_data/ on startup."""
from __future__ import annotations

import json
import logging
from functools import lru_cache
from pathlib import Path

from app.models.provider import Location, Provider

logger = logging.getLogger(__name__)

MOCK_DATA_DIR = Path(__file__).resolve().parent.parent.parent / "mock_data"
PROVIDERS_PATH = MOCK_DATA_DIR / "providers.json"
LOCATIONS_PATH = MOCK_DATA_DIR / "locations.json"


@lru_cache(maxsize=1)
def load_providers() -> list[Provider]:
    raw = json.loads(PROVIDERS_PATH.read_text())
    providers = [Provider.model_validate(p) for p in raw["providers"]]
    logger.info("loaded %d providers from %s", len(providers), PROVIDERS_PATH.name)
    return providers


@lru_cache(maxsize=1)
def load_locations() -> dict[str, Location]:
    raw = json.loads(LOCATIONS_PATH.read_text())
    locs = {loc["key"]: Location.model_validate(loc) for loc in raw["locations"]}
    logger.info("loaded %d locations from %s", len(locs), LOCATIONS_PATH.name)
    return locs


def resolve_location_to_latlng(text: str | None) -> tuple[float, float] | None:
    """Best-effort match of a free-form location string to a known centroid.

    Returns (lat, lng) or None if no match. Pure string heuristics; no LLM.
    """
    if not text:
        return None
    needle = text.strip().lower().replace(" ", "-")
    locs = load_locations()

    # 1. Exact key match
    if needle in locs:
        loc = locs[needle]
        return (loc.lat, loc.lng)

    # 2. Substring match on key or label
    for loc in locs.values():
        if needle in loc.key or needle in loc.label.lower():
            return (loc.lat, loc.lng)

    # 3. Token-level scoring — handles "Gulberg Lahore" matching "gulberg" not "dha-lahore"
    needle_tokens = {t for t in needle.replace("-", " ").split() if t}
    common_tokens = {"islamabad", "karachi", "lahore", "rawalpindi", "rwp"}
    best_score = 0
    best_loc: Location | None = None
    for loc in locs.values():
        loc_tokens = set(loc.key.replace("-", " ").split()) | set(
            loc.label.lower().replace(",", " ").split()
        )
        # Weight non-city tokens 3x — city alone is too generic to disambiguate
        score = sum(3 if t not in common_tokens else 1 for t in (needle_tokens & loc_tokens))
        if score > best_score:
            best_score = score
            best_loc = loc
    if best_loc is not None:
        return (best_loc.lat, best_loc.lng)

    return None
