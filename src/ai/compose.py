import os

import boto3


def _llm(prompt):
    model_id = os.environ.get("BEDROCK_MODEL_ID")
    if not model_id:
        return None
    try:
        r = boto3.client("bedrock-runtime").converse(
            modelId=model_id, messages=[{"role": "user", "content": [{"text": prompt}]}],
            inferenceConfig={"maxTokens": 150, "temperature": 0.3})
        return r["output"]["message"]["content"][0]["text"].strip()
    except Exception:
        return None  # always fall back to the template


def build_message(person, risk):
    first = (person.get("name") or "there").split()[0]
    lang = "Hindi" if person.get("language") == "hi" else "English"
    template = f"Hi {first}, it's cold today ({risk['summary']}). Hope you're keeping warm."
    prompt = (f"Write a warm 2-sentence check-in message in {lang} to {first}, an older person, about "
              f"today's cold weather. Fact: {risk['summary']}. Do not give medical advice or add "
              f"facts. Output only the message.")
    body = _llm(prompt) or template

    # Safety-critical lines are deterministic; the LLM only controls tone.
    safety = []
    if risk.get("co_warning"):
        safety.append("Heater safety: never sleep with a coal or charcoal heater burning in a "
                      "closed room. Keep a window slightly open.")
    if risk["level"] in ("HIGH", "SEVERE"):
        safety.append("Please stay indoors, layer up and keep warm drinks nearby.")
    safety.append("Please tap a button below so we know you're okay.")
    return {"checkin_text": body + "\n\n" + "\n".join(safety)}


def handler(event, _ctx):
    return build_message(event["person"], event["risk"])
