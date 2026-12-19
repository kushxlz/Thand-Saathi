
import json
import os

import boto3

import common
from ingestion.core import process_person

_sfn = None


def sfn():
    global _sfn
    _sfn = _sfn or boto3.client("stepfunctions")
    return _sfn


def _ok(body="ok"):
    return {"statusCode": 200, "body": body}


def handler(event, _ctx):
    headers = {
        k.lower(): v
        for k, v in (event.get("headers") or {}).items()
    }

    if headers.get(
        "x-telegram-bot-api-secret-token"
    ) != os.environ["WEBHOOK_SECRET"]:
        return {"statusCode": 403, "body": "forbidden"}

    update = json.loads(event.get("body") or "{}")

    # Telegram account linking
    msg = update.get("message")

    if msg and (msg.get("text") or "").startswith("/start "):
        role_id = msg["text"].split(" ", 1)[1].strip()
        role, separator, pid = role_id.partition("_")

        field = {
            "p": "person_chat_id",
            "c": "caretaker_chat_id",
        }.get(role)

        chat_id = msg["chat"]["id"]

        if separator and field and common.get_person(pid):
            common.table("PEOPLE_TABLE").update_item(
                Key={"person_id": pid},
                UpdateExpression=f"SET {field} = :c",
                ExpressionAttributeValues={":c": chat_id},
            )

            if role == "c":
                common.telegram(
                    "sendMessage",
                    chat_id=chat_id,
                    text=(
                        "Linked ✅ You're all set.\n\n"
                        "You can request a safety check-in for this "
                        "person anytime using the button below."
                    ),
                    reply_markup={
                        "inline_keyboard": [[
                            {
                                "text": "🔔 Check now",
                                "callback_data": f"manual:{pid}"
                            }
                        ]]
                    },
                )
            else:
                common.telegram(
                    "sendMessage",
                    chat_id=chat_id,
                    text="Linked ✅ You're all set.",
                )
        else:
            common.telegram(
                "sendMessage",
                chat_id=chat_id,
                text="This link is not valid.",
            )

        return _ok()

    # Telegram button callbacks
    cb = update.get("callback_query")

    if cb:
        action, separator, value = (
            cb.get("data") or ""
        ).partition(":")

        # Manual caretaker check-in
        if action == "manual" and separator:
            pid = value
            callback_chat = cb.get("message", {}).get(
                "chat", {}
            ).get("id")

            person = common.get_person(pid)

            # Only the registered caretaker can request this check-in.
            if (
                not person
                or not person.get("caretaker_chat_id")
                or str(person["caretaker_chat_id"]) != str(callback_chat)
            ):
                reply = "You are not authorised to request this check-in."
            elif not person.get("person_chat_id"):
                reply = (
                    "The person's Telegram is not linked yet. "
                    "Ask them to open their personal linking link first."
                )
            else:
                try:
                    result = process_person(person, manual=True)

                    if result["checkin_started"]:
                        reply = (
                            "Check-in requested ✅ "
                            "The person will receive a Telegram message shortly."
                        )
                    else:
                        reply = (
                            "A recent check-in is already within the "
                            "12-hour cooldown period. No duplicate was sent."
                        )
                except Exception:
                    reply = (
                        "Sorry, the check-in could not be started. "
                        "Please try again later."
                    )

            common.telegram(
                "answerCallbackQuery",
                callback_query_id=cb["id"],
                text=reply,
                show_alert=True,
            )

            return _ok()

        # Existing person check-in responses
        status = {
            "ok": "OK",
            "help": "HELP",
        }.get(action)

        item = common.table("CHECKINS_TABLE").get_item(
            Key={"checkin_id": value}
        ).get("Item") if separator else None

        reply = "This check-in has expired."

        if status and item:
            try:
                sfn().send_task_success(
                    taskToken=item["task_token"],
                    output=json.dumps({"status": status}),
                )

                common.log_event(
                    item["person_id"],
                    "ACK",
                    checkin_id=value,
                    status=status,
                )

                reply = (
                    "Thanks, stay warm! 🧣"
                    if status == "OK"
                    else "Alerting your caretaker now."
                )

            except Exception:
                pass

        common.telegram(
            "answerCallbackQuery",
            callback_query_id=cb["id"],
            text=reply,
        )

    return _ok()
