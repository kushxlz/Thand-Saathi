import json
import os
import time
import urllib.request
from decimal import Decimal

import boto3
from boto3.dynamodb.conditions import Key

_ddb = None


def table(env_name):
    global _ddb
    _ddb = _ddb or boto3.resource("dynamodb")
    return _ddb.Table(os.environ[env_name])


def to_ddb(obj):
    return json.loads(json.dumps(obj), parse_float=Decimal)


def _default(o):
    if isinstance(o, Decimal):
        return int(o) if o == o.to_integral_value() else float(o)
    raise TypeError(type(o))


def dumps(obj):
    return json.dumps(obj, default=_default)


def from_ddb(obj):
    return json.loads(dumps(obj))


def http_json(url, payload=None, timeout=8):
    data = json.dumps(payload).encode() if payload is not None else None
    req = urllib.request.Request(url, data=data,
                                 headers={"Content-Type": "application/json"} if data else {})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read())


def telegram(method, **payload):
    token = os.environ["TELEGRAM_BOT_TOKEN"]
    return http_json(f"https://api.telegram.org/bot{token}/{method}", payload)


def log_event(person_id, type_, **data):
    ts = int(time.time() * 1000)
    table("EVENTS_TABLE").put_item(Item=to_ddb({"person_id": person_id, "ts": ts, "type": type_, **data}))


def recent_events(person_id, limit=30):
    r = table("EVENTS_TABLE").query(KeyConditionExpression=Key("person_id").eq(person_id),
                                    ScanIndexForward=False, Limit=limit)
    return from_ddb(r["Items"])


def get_person(person_id):
    item = table("PEOPLE_TABLE").get_item(Key={"person_id": person_id}).get("Item")
    return from_ddb(item) if item else None
