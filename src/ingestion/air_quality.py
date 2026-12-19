
import calendar
import time
from urllib.parse import urlencode

from common import http_json


def classify_us_aqi(value):
    """Classify the US AQI scale. This is NOT the Indian CPCB scale."""

    if value is None:
        return "UNKNOWN"

    if value <= 50:
        return "GOOD"
    if value <= 100:
        return "MODERATE"
    if value <= 150:
        return "UNHEALTHY_FOR_SENSITIVE_GROUPS"
    if value <= 200:
        return "UNHEALTHY"
    if value <= 300:
        return "VERY_UNHEALTHY"

    return "HAZARDOUS"


def fetch(lat, lon):
    """Fetch modelled current air-quality conditions from Open-Meteo."""

    params = {
        "latitude": lat,
        "longitude": lon,
        "current": (
            "us_aqi,pm2_5,pm10,carbon_monoxide,"
            "nitrogen_dioxide,sulphur_dioxide,ozone"
        ),
        "timezone": "auto"
    }

    url = (
        "https://air-quality-api.open-meteo.com/v1/air-quality?"
        + urlencode(params)
    )

    response = http_json(url)
    current = response["current"]

    source_ts = (
        calendar.timegm(
            time.strptime(current["time"], "%Y-%m-%dT%H:%M")
        ) - response["utc_offset_seconds"]
    )

    us_aqi = current.get("us_aqi")

    return {
        "us_aqi": us_aqi,
        "aqi_scale": "US EPA",
        "level": classify_us_aqi(us_aqi),
        "pm2_5": current.get("pm2_5"),
        "pm10": current.get("pm10"),
        "carbon_monoxide": current.get("carbon_monoxide"),
        "nitrogen_dioxide": current.get("nitrogen_dioxide"),
        "sulphur_dioxide": current.get("sulphur_dioxide"),
        "ozone": current.get("ozone"),
        "source_ts": source_ts,
        "source": "open-meteo-cams"
    }
