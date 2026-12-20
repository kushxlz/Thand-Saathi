import common
from notification import notify
from notification.hospitals import (
    EMERGENCY_BUTTON_LABEL,
    INDIA_BOUNDING_BOX,
    build_hospital_keyboard,
    build_maps_hospitals_url,
    format_hospital_section_html,
    lookup_nearest_hospital,
)
def test_notify_handler_attaches_hospital_button_and_emergency_numbers(monkeypatch):
    sent = {}
    logged = {}

    # Mock lock release so this test doesn't access real DynamoDB.
    monkeypatch.setattr(
        notify,
        "release_checkin_lock",
        lambda pid, checkin_id: True,
    )

    monkeypatch.setattr(
        common,
        "get_person",
        lambda pid: {
            "caretaker_chat_id": "999888777",
            "city": "Howrah",
            "lat": 22.5958,
            "lon": 88.2636,
        },
    )

    monkeypatch.setattr(
        notify,
        "lookup_nearest_hospital",
        lambda city, lat=None, lon=None: {
            "found": True,
            "name": "Lakshmi Kamal Hospital",
            "address": "Andul Road, Howrah",
            "phone": None,
            "maps_url": "https://www.google.com/maps/search/hospital/@22.5958,88.2636,14z",
            "source": "amazon_location",
            "error": None,
        },
    )

    monkeypatch.setattr(
        common,
        "telegram",
        lambda method, **kw: sent.update({"method": method, **kw}),
    )

    monkeypatch.setattr(
        common,
        "log_event",
        lambda pid, etype, **kw: logged.update(
            {"pid": pid, "etype": etype, **kw}
        ),
    )

    result = notify.handler(
        {
            "person_id": "p1",
            "reason": "HELP",
            "name": "Dada & Dadi",
            "summary": "Feels like 5°C (< 8°C)",
            "checkin_id": "chk-1",
        },
        None,
    )

    assert result == {
        "reason": "HELP",
        "delivered": True,
        "hospital_source": "amazon_location",
    }

    assert sent["method"] == "sendMessage"
    assert sent["chat_id"] == 999888777
    assert sent["parse_mode"] == "HTML"
    assert sent["link_preview_options"] == {"is_disabled": True}
    assert "Dada &amp; Dadi" in sent["text"]
    assert "&lt; 8°C" in sent["text"]
    assert "Lakshmi Kamal Hospital" in sent["text"]
    assert "108" in sent["text"] and "112" in sent["text"]
    assert (
        sent["reply_markup"]["inline_keyboard"][0][0]["text"]
        == EMERGENCY_BUTTON_LABEL
    )
    assert logged["hospital_source"] == "amazon_location"
    assert logged["hospital_name"] == "Lakshmi Kamal Hospital"
    assert logged["hospital_has_phone"] is False