
"""Deterministic cold-exposure risk scoring.

Decision-support heuristic, NOT a medical diagnosis.

Environmental exposure is the primary risk driver. Individual vulnerability
can increase risk, but multiple vulnerability factors do not stack without
limit or independently create a SEVERE cold-weather classification.
"""

LEVELS = ["LOW", "MODERATE", "HIGH", "SEVERE"]
STALE_AFTER_S = 3 * 3600
CO_HEATERS = {"angithi", "coal", "gas"}


def wind_chill_c(temp_c, wind_kmh):
    """Environment Canada wind chill. Defined for T <= 10 C and wind >= 4.8 km/h."""
    if temp_c > 10 or wind_kmh < 4.8:
        return temp_c

    v = wind_kmh ** 0.16
    return (
        13.12
        + 0.6215 * temp_c
        - 11.37 * v
        + 0.3965 * temp_c * v
    )


def _base(apparent_c):
    """Score environmental cold exposure before personal vulnerability."""
    if apparent_c >= 12:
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
            "summary": "no weather data",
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

    # Use the colder of current apparent temperature and forecast low.
    exposure_temp = min(apparent, overnight_low)

    base_score = _base(exposure_temp)
    score = base_score

    reasons = [
        f"current temperature {temp:.1f}°C",
        f"current feels-like {apparent:.1f}°C",
        f"forecast overnight low {overnight_low:.1f}°C",
        f"current wind speed {wind:.1f} km/h",
    ]

    # Combine vulnerability factors into one modifier.
    age_vulnerable = profile.get("age", 0) >= 65
    lives_alone = bool(profile.get("lives_alone"))

    if age_vulnerable:
        reasons.append("age 65+ increases cold vulnerability")

    if lives_alone:
        reasons.append("living alone increases response vulnerability")

    vulnerable = age_vulnerable or lives_alone

    # Critical correction:
    # Vulnerability must not increase the score when environmental
    # exposure is LOW (base_score == 0).
    if vulnerable and base_score > 0:
        score += 1

    # Vulnerability alone cannot create SEVERE classification.
    if base_score < 3:
        score = min(score, 2)

    # Carbon monoxide warning is separate from cold-weather severity.
    co = (
        profile.get("heater") in CO_HEATERS
        and overnight_low <= 12
    )

    if co:
        reasons.append(
            "combustion heater in cold weather: carbon monoxide risk"
        )
        score = max(score, 1)

    score = min(score, 3)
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
        ),
    }
