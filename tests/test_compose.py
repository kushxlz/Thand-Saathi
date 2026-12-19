import os
os.environ.pop("BEDROCK_MODEL_ID", None)
from ai.compose import build_message


def risk(level="HIGH", co=False):
    return {"level": level, "summary": "feels-like 6°C, HIGH risk", "co_warning": co}


def test_template_fallback_without_bedrock():
    t = build_message({"name": "Asha Devi"}, risk())["checkin_text"]
    assert t.startswith("Hi Asha") and "tap a button" in t


def test_co_safety_line_is_deterministic():
    assert "window slightly open" in build_message({"name": "A"}, risk(co=True))["checkin_text"]
    assert "window slightly open" not in build_message({"name": "A"}, risk(co=False))["checkin_text"]
