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


class FakeGeoPlacesClient:
    def __init__(self, search_response=None, place_response=None, error=None):
        self.search_response = search_response or {}
        self.place_response = place_response or {}
        self.error = error
        self.last_search_kwargs = None
        self.last_place_kwargs = None

    def search_text(self, **kwargs):
        self.last_search_kwargs = kwargs
        if self.error:
            raise self.error
        return self.search_response

    def get_place(self, **kwargs):
        self.last_place_kwargs = kwargs
        return self.place_response


def test_found_with_verified_phone_and_bias_position():
    client = FakeGeoPlacesClient(
        search_response={
            "ResultItems": [
                {
                    "PlaceId": "p1",
                    "Title": "City Care & Trauma Hospital",
                    "Address": {"Label": "12 Park St, Howrah, WB"},
                    "Contacts": {"Phones": [{"Value": "+913326001122"}]},
                }
            ]
        }
    )
    res = lookup_nearest_hospital(
        "Howrah", lat=22.5958, lon=88.2636, client=client, enabled=True
    )

    assert res["found"] is True
    assert res["source"] == "amazon_location"
    assert res["phone"] == "+913326001122"
    # Amazon Location uses [lon, lat] order and excludes BoundingBox when BiasPosition is set
    assert client.last_search_kwargs["BiasPosition"] == [88.2636, 22.5958]
    assert "BoundingBox" not in client.last_search_kwargs["Filter"]

    body = format_hospital_section_html(res)
    assert "City Care &amp; Trauma Hospital" in body
    assert "+913326001122" in body
    assert "108" in body and "112" in body


def test_city_only_uses_india_bounding_box():
    client = FakeGeoPlacesClient(
        search_response={
            "ResultItems": [
                {
                    "PlaceId": "p2",
                    "Title": "District Hospital",
                    "Address": {"Label": "Station Rd, Gaya, Bihar"},
                }
            ]
        },
        place_response={},
    )
    res = lookup_nearest_hospital("Gaya", client=client, enabled=True)

    assert res["found"] is True
    assert res["phone"] is None
    assert "BiasPosition" not in client.last_search_kwargs
    assert client.last_search_kwargs["Filter"]["BoundingBox"] == INDIA_BOUNDING_BOX

    body = format_hospital_section_html(res)
    assert "Phone not listed" in body
    assert "108" in body and "112" in body


def test_get_place_recovers_missing_phone():
    client = FakeGeoPlacesClient(
        search_response={
            "ResultItems": [
                {
                    "PlaceId": "p3",
                    "Title": "Metro Hospital",
                    "Address": {"Label": "Main Rd, Lucknow"},
                }
            ]
        },
        place_response={"Contacts": {"Phones": [{"Value": "+915221234567"}]}},
    )
    res = lookup_nearest_hospital("Lucknow", client=client, enabled=True)

    assert res["found"] is True
    assert res["phone"] == "+915221234567"
    assert client.last_place_kwargs["PlaceId"] == "p3"


def test_api_failure_falls_back_cleanly():
    client = FakeGeoPlacesClient(error=RuntimeError("timeout"))
    res = lookup_nearest_hospital("Patna", client=client, enabled=True)

    assert res["found"] is False
    assert res["source"] == "maps_fallback"
    assert res["error"] == "RuntimeError"
    assert "google.com/maps/search/" in res["maps_url"]

    body = format_hospital_section_html(res)
    assert "unavailable" in body.lower()
    assert "108" in body and "112" in body


def test_button_markup_and_maps_url():
    url = build_maps_hospitals_url("Kolkata")
    kb = build_hospital_keyboard(url)
    button = kb["inline_keyboard"][0][0]

    assert button["text"] == EMERGENCY_BUTTON_LABEL
    assert button["url"].startswith("https://www.google.com/maps/")
    assert "Kolkata" in button["url"]


def test_notify_handler_attaches_hospital_button_and_emergency_numbers(monkeypatch):
    sent = {}
    logged = {}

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
        lambda pid, etype, **kw: logged.update({"pid": pid, "etype": etype, **kw}),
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
    assert sent["reply_markup"]["inline_keyboard"][0][0]["text"] == EMERGENCY_BUTTON_LABEL
    assert logged["hospital_source"] == "amazon_location"
    assert logged["hospital_name"] == "Lakshmi Kamal Hospital"
    assert logged["hospital_has_phone"] is False