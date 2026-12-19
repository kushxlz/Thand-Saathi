from __future__ import annotations

import html
import logging
import os
from typing import Any
from urllib.parse import quote_plus

logger = logging.getLogger(__name__)

# [westward_lon, southern_lat, eastward_lon, northern_lat] for India.
# Used when lat/lon are absent, since geo-places SearchText requires one of
# BiasPosition, Filter.BoundingBox, or Filter.Circle.
INDIA_BOUNDING_BOX = [68.1, 6.7, 97.4, 37.1]

EMERGENCY_BUTTON_LABEL = "🏥 Nearest Hospitals (Map)"
EMERGENCY_LINE_HTML = (
    "<b>Emergency numbers (India):</b> <b>108</b> (Ambulance) / "
    "<b>112</b> (National Emergency)"
)


def build_maps_hospitals_url(
    city: str,
    lat: float | None = None,
    lon: float | None = None,
) -> str:
    """Return a live Google Maps hospital search URL (no API key required)."""
    if lat is not None and lon is not None:
        return f"https://www.google.com/maps/search/hospital/@{lat},{lon},14z"

    clean_city = (city or "").strip()
    if not clean_city:
        query_text = "hospital near me India"
    elif "india" in clean_city.lower():
        query_text = f"hospital near {clean_city}"
    else:
        query_text = f"hospital near {clean_city}, India"

    return f"https://www.google.com/maps/search/?api=1&query={quote_plus(query_text)}"


def _create_location_client() -> Any:
    import boto3
    from botocore.config import Config

    region = (
        os.environ.get("AWS_LOCATION_REGION")
        or os.environ.get("AWS_REGION")
        or "ap-south-1"
    )
    cfg = Config(
        connect_timeout=2,
        read_timeout=3,
        retries={"max_attempts": 1},
    )
    return boto3.client("geo-places", region_name=region, config=cfg)


def _extract_verified_phone(item: dict[str, Any]) -> str | None:
    contacts = item.get("Contacts") or {}
    phones = contacts.get("Phones") or []
    for entry in phones:
        value = str(entry.get("Value") or "").strip()
        if value:
            return value
    return None


def _is_enabled(enabled: bool | None) -> bool:
    if enabled is not None:
        return enabled
    return os.environ.get("ENABLE_LOCATION_SERVICE", "true").strip().lower() in {
        "1",
        "true",
        "yes",
        "on",
    }


def lookup_nearest_hospital(
    city: str,
    lat: float | None = None,
    lon: float | None = None,
    *,
    client: Any = None,
    enabled: bool | None = None,
) -> dict[str, Any]:
    """
    Best-effort hospital lookup via Amazon Location Service (geo-places).
    Always returns a valid Google Maps fallback URL and never raises.
    """
    maps_url = build_maps_hospitals_url(city, lat=lat, lon=lon)
    fallback: dict[str, Any] = {
        "found": False,
        "name": None,
        "address": None,
        "phone": None,
        "maps_url": maps_url,
        "source": "maps_fallback",
        "error": None,
    }

    if not _is_enabled(enabled):
        fallback["source"] = "disabled"
        return fallback

    clean_city = (city or "").strip()
    if not clean_city and (lat is None or lon is None):
        fallback["error"] = "missing_location"
        return fallback

    try:
        loc = client if client is not None else _create_location_client()
        query_text = f"hospital in {clean_city}, India" if clean_city else "hospital"

        params: dict[str, Any] = {
            "QueryText": query_text,
            "MaxResults": 1,
            "AdditionalFeatures": ["Contact"],
        }

        # geo-places uses [longitude, latitude] order and requires exactly one of
        # BiasPosition, Filter.BoundingBox, or Filter.Circle.
        if lat is not None and lon is not None:
            params["BiasPosition"] = [float(lon), float(lat)]
            params["Filter"] = {"IncludeCountries": ["IND"]}
        else:
            params["Filter"] = {
                "BoundingBox": INDIA_BOUNDING_BOX,
                "IncludeCountries": ["IND"],
            }

        response = loc.search_text(**params)
        items = response.get("ResultItems") or []
        if not items:
            fallback["error"] = "no_results"
            return fallback

        top = items[0]
        name = str(top.get("Title") or "").strip() or None
        address_obj = top.get("Address") or {}
        address = str(address_obj.get("Label") or "").strip() or None
        phone = _extract_verified_phone(top)

        # Best-effort follow-up via GetPlace if SearchText omitted contact info
        place_id = top.get("PlaceId")
        if not phone and place_id:
            try:
                details = loc.get_place(
                    PlaceId=place_id,
                    AdditionalFeatures=["Contact"],
                )
                phone = _extract_verified_phone(details)
            except Exception as detail_exc:
                logger.info(
                    "get_place contact lookup skipped: %s",
                    type(detail_exc).__name__,
                )

        if not name and not address:
            fallback["error"] = "empty_place_fields"
            return fallback

        return {
            "found": True,
            "name": name or "Hospital",
            "address": address,
            "phone": phone,
            "maps_url": maps_url,
            "source": "amazon_location",
            "error": None,
        }

    except Exception as exc:
        logger.warning(
            "Location Service lookup failed (%s); using Maps fallback",
            type(exc).__name__,
        )
        fallback["error"] = type(exc).__name__
        return fallback


def format_hospital_section_html(hospital: dict[str, Any]) -> str:
    """Format the hospital + 108/112 block for Telegram parse_mode='HTML'."""
    lines: list[str] = []

    if hospital.get("found"):
        safe_name = html.escape(hospital.get("name") or "Hospital")
        lines.append(f"<b>Nearest hospital:</b> {safe_name}")
        if hospital.get("address"):
            lines.append(html.escape(hospital["address"]))
        if hospital.get("phone"):
            lines.append(f"<b>Phone:</b> {html.escape(hospital['phone'])}")
        else:
            lines.append(
                "<i>Phone not listed — tap the button below for tap-to-call &amp; directions.</i>"
            )
    else:
        lines.append(
            "<i>Live hospital lookup unavailable right now — tap the button below "
            "for nearest hospitals, ratings, and directions.</i>"
        )

    lines.append("")
    lines.append(EMERGENCY_LINE_HTML)
    return "\n".join(lines)


def build_hospital_keyboard(maps_url: str) -> dict[str, Any]:
    """Telegram inline_keyboard markup with the mandatory Google Maps button."""
    return {
        "inline_keyboard": [
            [{"text": EMERGENCY_BUTTON_LABEL, "url": maps_url}]
        ]
    }