from risk_engine.risk import assess, wind_chill_c

NOW = 1_800_000_000


def wx(temp, wind=10, low=None, age=0):
    return {"temp_c": temp, "wind_kmh": wind, "min_temp_c": temp if low is None else low,
            "source_ts": NOW - age}


def test_wind_chill_reference_value():
    assert round(wind_chill_c(-20, 30)) == -33  # Environment Canada table


def test_wind_chill_not_applied_when_warm_or_calm():
    assert wind_chill_c(15, 30) == 15
    assert wind_chill_c(5, 3) == 5


def test_levels_by_temperature():
    p = {}
    assert assess(wx(20, 0), p, NOW)["level"] == "LOW"
    assert assess(wx(10, 0), p, NOW)["level"] == "MODERATE"
    assert assess(wx(6, 0), p, NOW)["level"] == "HIGH"
    assert assess(wx(2, 0), p, NOW)["level"] == "SEVERE"


def test_overnight_low_drives_risk():
    assert assess(wx(14, 0, low=3), {}, NOW)["level"] == "SEVERE"


def test_vulnerability_modifiers_and_cap():
    base = assess(wx(10, 0), {}, NOW)["score"]
    both = assess(wx(10, 0), {"age": 70, "lives_alone": True}, NOW)["score"]
    assert both == base + 2
    assert assess(wx(0, 0), {"age": 80, "lives_alone": True}, NOW)["score"] == 3


def test_modifiers_do_not_raise_a_warm_day():
    assert assess(wx(22, 0), {"age": 80, "lives_alone": True}, NOW)["level"] == "LOW"


def test_co_warning_for_combustion_heater():
    r = assess(wx(11, 0, low=9), {"heater": "angithi"}, NOW)
    assert r["co_warning"] and r["level"] != "LOW"
    assert not assess(wx(11, 0, low=9), {"heater": "electric"}, NOW)["co_warning"]


def test_stale_low_is_unknown_not_all_clear():
    r = assess(wx(20, 0, age=5 * 3600), {}, NOW)
    assert r["stale"] and r["level"] == "UNKNOWN" and r["confidence"] == "low"


def test_stale_high_stays_cautious():
    assert assess(wx(2, 0, age=5 * 3600), {}, NOW)["level"] == "SEVERE"


def test_no_weather():
    assert assess(None, {}, NOW)["level"] == "UNKNOWN"
