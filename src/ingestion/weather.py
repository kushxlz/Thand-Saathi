
import calendar
import time
from urllib.parse import urlencode

from common import http_json


def geocode(city):
    r = http_json(
        "https://geocoding-api.open-meteo.com/v1/search?"
        + urlencode({
            "name": city,
            "count": 1,
            "country_code": "IN"
        })
    )

    res = (r.get("results") or [None])[0]
    if not res:
        raise ValueError(f"city not found: {city}")

    return {
        "lat": res["latitude"],
        "lon": res["longitude"],
        "city": res["name"]
    }


def fetch(lat, lon):
    q = urlencode({
        "latitude": lat,
        "longitude": lon,
        "current": "temperature_2m,apparent_temperature,wind_speed_10m",
        "daily": "temperature_2m_min",
        "forecast_days": 1,
        "timezone": "auto"
    })

    r = http_json("https://api.open-meteo.com/v1/forecast?" + q)

    cur = r["current"]

    src_ts = (
        calendar.timegm(
            time.strptime(cur["time"], "%Y-%m-%dT%H:%M")
        ) - r["utc_offset_seconds"]
    )

    return {
        "temp_c": cur["temperature_2m"],
        "apparent_c": cur["apparent_temperature"],
        "wind_kmh": cur["wind_speed_10m"],
        "min_temp_c": r["daily"]["temperature_2m_min"][0],
        "source_ts": src_ts,
        "source": "open-meteo"
    }
