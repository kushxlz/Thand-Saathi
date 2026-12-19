import json
import os
import uuid

import common
from ingestion import weather
from ingestion.core import process_person


def _resp(code, body):
    return {"statusCode": code, "headers": {"Content-Type": "application/json"}, "body": common.dumps(body)}


def handler(event, _ctx):
    route = event["routeKey"]
    pid = (event.get("pathParameters") or {}).get("id")
    body = json.loads(event.get("body") or "{}")
    try:
        if route == "POST /people":
            geo = weather.geocode(body["city"])
            pid = uuid.uuid4().hex[:8]
            person = {"person_id": pid, "name": body["name"], "age": int(body.get("age", 70)),
                      "lives_alone": bool(body.get("lives_alone", True)), "heater": body.get("heater", "none"),
                      "language": body.get("language", "en"), **geo}
            common.table("PEOPLE_TABLE").put_item(Item=common.to_ddb(person))
            bot = os.environ.get("BOT_USERNAME", "")
            return _resp(201, {**person, "person_link": f"https://t.me/{bot}?start=p_{pid}",
                               "caretaker_link": f"https://t.me/{bot}?start=c_{pid}"})
        if route == "GET /people":
            return _resp(200, common.from_ddb(common.table("PEOPLE_TABLE").scan()["Items"]))
        if route == "GET /people/{id}":
            person = common.get_person(pid)
            if not person:
                return _resp(404, {"error": "not found"})
            return _resp(200, {"person": person, "events": common.recent_events(pid, 25)})
        if route == "POST /people/{id}/run":
            person = common.get_person(pid)
            if not person:
                return _resp(404, {"error": "not found"})
            return _resp(200, process_person(person, simulate=body.get("simulate"),
                                             force=bool(body.get("force")),
                                             ack_timeout=body.get("ack_timeout_seconds")))
    except (KeyError, ValueError) as e:
        return _resp(400, {"error": str(e)})
    return _resp(404, {"error": "no route"})
