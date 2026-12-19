"""Thread-safe JSON data store for KhaliSlot."""

from __future__ import annotations

import json
import threading
from pathlib import Path
from typing import Any

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"
_LOCK = threading.RLock()


def _path(filename: str) -> Path:
    return DATA_DIR / filename


def load_json(filename: str) -> Any:
    with _LOCK:
        path = _path(filename)
        if not path.exists():
            return []
        return json.loads(path.read_text(encoding="utf-8"))


def save_json(filename: str, payload: Any) -> None:
    with _LOCK:
        path = _path(filename)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")


def list_merchants() -> list[dict[str, Any]]:
    return load_json("merchants.json")


def get_merchant(merchant_id: str) -> dict[str, Any] | None:
    for m in list_merchants():
        if m["id"].upper() == merchant_id.upper():
            return m
    return None


def list_catalog(merchant_id: str | None = None) -> list[dict[str, Any]]:
    items = load_json("catalog.json")
    if merchant_id:
        return [i for i in items if i["merchant_id"].upper() == merchant_id.upper()]
    return items


def list_customers() -> list[dict[str, Any]]:
    return load_json("customers.json")


def list_offers(merchant_id: str | None = None) -> list[dict[str, Any]]:
    offers = load_json("offers.json")
    if merchant_id:
        return [o for o in offers if o["merchant_id"].upper() == merchant_id.upper()]
    return offers


def list_redemptions(merchant_id: str | None = None) -> list[dict[str, Any]]:
    rows = load_json("redemptions.json")
    if merchant_id:
        return [r for r in rows if r["merchant_id"].upper() == merchant_id.upper()]
    return rows


def list_campaigns(merchant_id: str | None = None) -> list[dict[str, Any]]:
    campaigns = load_json("campaigns.json")
    if merchant_id:
        return [c for c in campaigns if c["merchant_id"].upper() == merchant_id.upper()]
    return campaigns


def get_campaign(campaign_id: str) -> dict[str, Any] | None:
    for c in load_json("campaigns.json"):
        if c["id"] == campaign_id:
            return c
    return None


def upsert_campaign(campaign: dict[str, Any]) -> dict[str, Any]:
    with _LOCK:
        campaigns = load_json("campaigns.json")
        for idx, existing in enumerate(campaigns):
            if existing["id"] == campaign["id"]:
                campaigns[idx] = campaign
                break
        else:
            campaigns.insert(0, campaign)
        save_json("campaigns.json", campaigns)
    return campaign
