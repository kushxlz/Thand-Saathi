
from risk_engine.risk import assess, wind_chill_c

NOW = 1_800_000_000


def wx(temp, wind=10, low=None, age=0):
    return {
        "temp_c": temp,
        "wind_kmh": wind,
        "min_temp_c": temp if low is None else low,
        "source_ts": NOW - age,
    }


def test_wind_chill_reference_value():
    assert round(wind_chill_c(-20, 30)) == -33  # Environment Canada table


def test_wind_chill_not_applied_when_warm_or_calm():
    assert wind_chill_c(15, 30) == 15
    assert wind_chill_c(5, 3) == 5


def test_levels_by_temperature():
    profile = {}

    assert assess(wx(20, 0), profile, NOW)["level"] == "LOW"
    assert assess(wx(10, 0), profile, NOW)["level"] == "MODERATE"
    assert assess(wx(6, 0), profile, NOW)["level"] == "HIGH"
    assert assess(wx(2, 0), profile, NOW)["level"] == "SEVERE"


def test_overnight_low_drives_risk():
    result = assess(wx(14, 0, low=3), {}, NOW)

    assert result["level"] == "SEVERE"
    assert result["score"] == 3


def test_vulnerability_modifiers_are_bounded():
    base = assess(wx(10, 0), {}, NOW)["score"]

    both = assess(
        wx(10, 0),
        {"age": 70, "lives_alone": True},
        NOW,
    )

    # Age and living alone together add only one point, not two.
    assert both["score"] == base + 1
    assert both["level"] == "HIGH"

    # Vulnerability alone must not push mild exposure to SEVERE.
    mild = assess(
        wx(12, 0, low=12),
        {"age": 70, "lives_alone": True},
        NOW,
    )
    assert mild["level"] == "LOW"
    assert mild["score"] == 0

    # Severe environmental exposure can still produce SEVERE risk.
    severe = assess(
        wx(0, 0),
        {"age": 80, "lives_alone": True},
        NOW,
    )
    assert severe["score"] == 3
    assert severe["level"] == "SEVERE"


def test_mild_12_degree_night_does_not_become_severe():
    weather = wx(12, 0, low=12)

    ordinary = assess(
        weather,
        {"age": 25, "lives_alone": False, "heater": "electric"},
        NOW,
    )

    vulnerable = assess(
        weather,
        {"age": 70, "lives_alone": True, "heater": "electric"},
        NOW,
    )

    assert ordinary["level"] == "LOW"
    assert vulnerable["level"] == "LOW"
    assert vulnerable["level"] != "SEVERE"


def test_modifiers_do_not_raise_a_warm_day():
    result = assess(
        wx(22, 0),
        {"age": 80, "lives_alone": True},
        NOW,
    )

    assert result["level"] == "LOW"
    assert result["score"] == 0


def test_co_warning_for_combustion_heater():
    result = assess(
        wx(11, 0, low=9),
        {"heater": "angithi"},
        NOW,
    )

    assert result["co_warning"] is True
    assert result["level"] != "LOW"

    electric = assess(
        wx(11, 0, low=9),
        {"heater": "electric"},
        NOW,
    )

    assert electric["co_warning"] is False


def test_stale_low_is_unknown_not_all_clear():
    result = assess(wx(20, 0, age=5 * 3600), {}, NOW)

    assert result["stale"] is True
    assert result["level"] == "UNKNOWN"
    assert result["confidence"] == "low"


def test_stale_high_stays_cautious():
    result = assess(wx(2, 0, age=5 * 3600), {}, NOW)

    assert result["level"] == "SEVERE"
    assert result["stale"] is True


def test_no_weather():
    result = assess(None, {}, NOW)

    assert result["level"] == "UNKNOWN"
    assert result["score"] is None
    assert result["stale"] is True
    assert result["confidence"] == "none"
