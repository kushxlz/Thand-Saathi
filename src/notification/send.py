import time

import common


def handler(event, _ctx):
    pid, cid = event["person_id"], event["checkin_id"]
    person = common.get_person(pid)
    chat = person and person.get("person_chat_id")
    if not chat:
        raise RuntimeError("person has not linked Telegram yet")
    common.table("CHECKINS_TABLE").put_item(Item={
        "checkin_id": cid, "person_id": pid, "task_token": event["task_token"],
        "expires": int(time.time()) + 86400})
    common.telegram("sendMessage", chat_id=int(chat), text=event["message"]["checkin_text"],
                    reply_markup={"inline_keyboard": [[
                        {"text": "✅ I'm okay", "callback_data": f"ok:{cid}"},
                        {"text": "🆘 I need help", "callback_data": f"help:{cid}"}]]})
    common.log_event(pid, "CHECKIN_SENT", checkin_id=cid)
