
import html
import logging

import common
from notification.hospitals import (
    build_hospital_keyboard,
    format_hospital_section_html,
    lookup_nearest_hospital,
)

logger = logging.getLogger(__name__)

TEXT = {
    "NO_REPLY": "⚠️ {name} hasn't replied to the cold-weather check-in. Conditions: {summary}. Please call them.",
    "HELP": "🆘 {name} tapped 'I need help' on the cold-weather check-in. Conditions: {summary}. Please contact them now.",
    "SEND_FAILED": "⚠️ We couldn't reach {name} for the cold-weather check-in (not linked or delivery failed). "
                   "Conditions: {summary}. Please check on them.",
}


def _to_float(value):
    if value is None or value == "":
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def handler(event, _ctx):
    pid, reason = event["person_id"], event["reason"]

    # Manual check-in timeout: record it without alerting the caretaker.
    if reason == "MANUAL_NO_REPLY":
        common.log_event(
            pid,
            "MANUAL_CHECKIN_UNANSWERED",
            checkin_id=event["checkin_id"],
            alert_sent=False
        )

        logger.info(
            "manual_checkin_unanswered pid=%s checkin_id=%s",
            pid,
            event["checkin_id"]
        )

        return {
            "reason": reason,
            "delivered": False
        }

    person = common.get_person(pid) or {}
    chat = person.get("caretaker_chat_id")
    delivered = False
    hospital = None

    if chat:
        city = person.get("city") or event.get("city") or ""
        lat = _to_float(
            person.get("lat")
            if person.get("lat") is not None
            else event.get("lat")
        )
        lon = _to_float(
            person.get("lon")
            if person.get("lon") is not None
            else event.get("lon")
        )

        hospital = lookup_nearest_hospital(
            city=city,
            lat=lat,
            lon=lon
        )

        logger.info(
            "hospital_lookup pid=%s source=%s has_phone=%s error=%s",
            pid,
            hospital["source"],
            bool(hospital["phone"]),
            hospital["error"],
        )

        base_text = TEXT[reason].format(
            name=event["name"],
            summary=event["summary"]
        )

        full_text = (
            f"{html.escape(base_text, quote=False)}\n\n"
            f"{format_hospital_section_html(hospital)}"
        )

        common.telegram(
            "sendMessage",
            chat_id=int(chat),
            text=full_text,
            parse_mode="HTML",
            link_preview_options={"is_disabled": True},
            reply_markup=build_hospital_keyboard(hospital["maps_url"]),
        )

        delivered = True

    event_meta = {
        "reason": reason,
        "checkin_id": event["checkin_id"],
        "delivered": delivered,
    }

    if hospital is not None:
        event_meta["hospital_source"] = hospital["source"]

        if hospital["name"]:
            event_meta["hospital_name"] = hospital["name"]

        event_meta["hospital_has_phone"] = bool(hospital["phone"])

    common.log_event(pid, "ESCALATION", **event_meta)

    return {
        "reason": reason,
        "delivered": delivered,
        "hospital_source": hospital["source"] if hospital else None,
    }
