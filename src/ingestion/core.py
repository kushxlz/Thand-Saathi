
"""Shared logic: fetch weather, score risk, decide whether to start a check-in."""
import json
import os
import time

import boto3

import common
from risk_engine import risk
from ingestion import weather, air_quality

COOLDOWN_S = 12 * 3600
_sfn = None


def sfn():
    global _sfn
    _sfn = _sfn or boto3.client("stepfunctions")
    return _sfn


def _latest_weather(person_id):
    for e in common.recent_events(person_id, 20):
        if e["type"] == "WX":
            return e["weather"]
    return None


def _last_checkin_age(person_id, now):
    for e in common.recent_events(person_id, 50):
        if e["type"] == "CHECKIN_SENT":
            return now - e["ts"] / 1000
    return None


def process_person(
    person,
    simulate=None,
    force=False,
    ack_timeout=None,
    manual=False
):
    pid, now, fetch_error = person["person_id"], time.time(), None

    # 1. Fetch weather
    if simulate:
        w = {
            "temp_c": simulate["temp_c"],
            "apparent_c": simulate.get("apparent_c"),
            "wind_kmh": simulate.get("wind_kmh", 10),
            "min_temp_c": simulate.get("min_temp_c", simulate["temp_c"]),
            "source_ts": now,
            "source": "simulated"
        }
    else:
        try:
            w = weather.fetch(person["lat"], person["lon"])
        except Exception as e:
            fetch_error = str(e)
            w = _latest_weather(pid)

    # 2. Assess cold-weather risk
    r = risk.assess(w, person, now)

    # 3. Fetch air quality independently
    aq, aq_error = None, None

    try:
        aq = air_quality.fetch(person["lat"], person["lon"])
    except Exception as e:
        aq_error = str(e)

    # 4. Store weather and AQI event
    common.log_event(
        pid,
        "WX",
        weather=w,
        air_quality=aq,
        risk=r,
        fetch_error=fetch_error,
        air_quality_error=aq_error
    )

    # 5. Update DynamoDB
    update_expression = "SET last_risk = :r, last_checked = :t"

    expression_values = {
        ":r": common.to_ddb(r),
        ":t": int(now)
    }

    if aq is not None:
        update_expression += ", last_air_quality = :aq"
        expression_values[":aq"] = common.to_ddb(aq)

    common.table("PEOPLE_TABLE").update_item(
        Key={"person_id": pid},
        UpdateExpression=update_expression,
        ExpressionAttributeValues=expression_values
    )

    # 6. Decide whether to start a check-in
    started = False
    risky = r["level"] in ("MODERATE", "HIGH", "SEVERE")

    # Manual requests bypass both the risk threshold and the 12-hour cooldown.
    # Automatic requests still obey the risk threshold and cooldown.
    should_check_in = manual or (risky and (
        force
        or (
            (age := _last_checkin_age(pid, now)) is None
            or age > COOLDOWN_S
        )
    ))

    if should_check_in:
        payload = {
            "person_id": pid,
            "risk": r,
            "checkin_mode": "MANUAL" if manual else "AUTOMATIC",
            "person": {
                k: person.get(k)
                for k in (
                    "name", "age", "lives_alone",
                    "heater", "language"
                )
            },
            "ack_timeout_seconds": int(
                ack_timeout
                or os.environ.get("CHECKIN_TIMEOUT_SECONDS", 900)
            )
        }

        try:
            sfn().start_execution(
                stateMachineArn=os.environ["STATE_MACHINE_ARN"],
                name=f"{pid}-{int(now)}",
                input=json.dumps(payload)
            )
            started = True

        except sfn().exceptions.ExecutionAlreadyExists:
            pass

    return {
        "person_id": pid,
        "risk": r,
        "air_quality": aq,
        "air_quality_error": aq_error,
        "checkin_started": started,
        "manual": manual
    }
