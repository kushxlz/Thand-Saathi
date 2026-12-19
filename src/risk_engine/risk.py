"""Deterministic cold-exposure risk scoring.

Decision-support heuristic, NOT a medical diagnosis. Thresholds are simple and
documented so they are easy to defend and to change.
"""

LEVELS = ["LOW", "MODERATE", "HIGH", "SEVERE"]
STALE_AFTER_S = 3 * 3600
CO_HEATERS = {"angithi", "coal", "gas"}


def wind_chill_c(temp_c, wind_kmh):
    """Environment Canada wind chill. Defined for T <= 10 C and wind >= 4.8 km/h."""
    if temp_c > 10 or wind_kmh < 4.8:
        return temp_c
    v = wind_kmh ** 0.16
    return 13.12 + 0.6215 * temp_c - 11.37 * v + 0.3965 * temp_c * v


def _base(apparent_c):
    if apparent_c > 12:
        return 0
    if apparent_c > 8:
        return 1
    if apparent_c > 4:
        return 2
    return 3



def assess(weather, profile, now):
    """Assess current and overnight cold exposure.

    weather: temp_c, apparent_c, wind_kmh, min_temp_c,
             source_ts (epoch seconds).
    profile: age, lives_alone, heater.
    """

    if not weather:
        return {
            "level": "UNKNOWN",
            "score": None,
            "apparent_c": None,
            "co_warning": False,
            "stale": True,
            "data_age_s": None,
            "confidence": "none",
            "reasons": ["no weather data available"],
            "summary": "no weather data"
        }

    data_age = max(0, int(now - weather["source_ts"]))
    stale = data_age > STALE_AFTER_S

    temp = weather["temp_c"]
    overnight_low = weather["min_temp_c"]
    wind = weather["wind_kmh"]

    # Prefer Open-Meteo's apparent temperature.
    # Fallback supports older weather records and test fixtures.
    apparent = weather.get("apparent_c")

    if apparent is None:
        apparent = wind_chill_c(temp, wind)

    # Do not apply current wind speed to the overnight forecast.
    # Use the colder of current apparent temperature and forecast low
    # for conservative risk scoring.
    exposure_temp = min(apparent, overnight_low)

    score = _base(exposure_temp)

    reasons = [
        f"current temperature {temp:.1f}°C",
        f"current feels-like {apparent:.1f}°C",
        f"forecast overnight low {overnight_low:.1f}°C",
        f"current wind speed {wind:.1f} km/h"
    ]

    if score >= 1:
        if profile.get("age", 0) >= 65:
            score += 1
            reasons.append("age 65+ raises risk")

        if profile.get("lives_alone"):
            score += 1
            reasons.append("lives alone raises risk")

    score = min(score, 3)

    co = (
        profile.get("heater") in CO_HEATERS
        and overnight_low <= 12
    )

    if co:
        reasons.append(
            "combustion heater in cold weather: carbon monoxide risk"
        )
        score = max(score, 1)

    level = LEVELS[score]

    if stale and score == 0:
        level = "UNKNOWN"

    if stale:
        reasons.append(f"data is {data_age // 3600}h old")

    return {
        "level": level,
        "score": score,
        "apparent_c": round(apparent, 1),
        "co_warning": co,
        "stale": stale,
        "data_age_s": data_age,
        "confidence": "low" if stale else "high",
        "reasons": reasons,
        "summary": (
            f"current feels-like {apparent:.1f}°C, "
            f"overnight low {overnight_low:.1f}°C, {level} risk"
        )
    }
