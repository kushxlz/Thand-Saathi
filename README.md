# Thand Saathi ❄️
Winter check-ins for someone you care about. A caretaker registers a vulnerable person (e.g. an elderly parent living alone). The system watches the weather, scores cold risk, checks in via Telegram, and **escalates to the caretaker on no reply or a help request**.

Built for Winter Hacks 2026. Risk scores are decision support, not medical advice.

## Layout
```
src/
  common/        shared helpers (DynamoDB, Telegram, events)
  risk_engine/   deterministic risk scoring (risk.py)
  ingestion/     weather fetch, scoring, check-in trigger (weather, core, ingest)
  ai/            Bedrock message phrasing, template fallback (compose)
  notification/  Telegram send, caretaker alerts, webhook (send, notify, webhook)
  workflows/     Step Functions definition (statemachine.asl.json)
  api/           HTTP API handlers for the status page
  agents/        reserved for the optional Strands agent (stretch)
infrastructure/  SAM template and scripts
frontend/        status page
data/            local-only analysis (pandas), not deployed
docs/            project guide
tests/           unit tests
```

## Architecture
```
EventBridge (3h) -> ingestion.ingest -> Open-Meteo -> risk_engine (deterministic) -> DynamoDB
   risk >= MODERATE and no check-in in last 12h
   -> Step Functions: ai.compose -> notification.send --waitForTaskToken--> notification.webhook (button tap)
      timeout / HELP / send failure -> notification.notify (caretaker alert)
```

## Local setup
```
python3 -m venv venv && source venv/bin/activate
pip install -r requirements-dev.txt
python -m pytest -q
```
(`requirements-eval.txt` is only for analysis scripts in `data/`.)

## Deploy (from the repo root)
1. Create a Telegram bot with @BotFather; keep the token and username.
2. `sam build -t infrastructure/template.yaml`
3. `sam deploy --guided` (region ap-south-1). Enter the bot token, an 8+ char webhook secret, the bot username. Leave `BedrockModelId` empty at first.
4. `bash infrastructure/scripts/set_webhook.sh <BOT_TOKEN> <WebhookUrl output> <WEBHOOK_SECRET>`
5. Put `ApiUrl` into `frontend/config.js`, open `frontend/index.html`.
6. Add a person, open both Telegram links, press **Simulate cold wave**.

## Known gaps (MVP)
- No auth on the API (add Cognito); use test data only.
- Bot token is a stack parameter; use Secrets Manager for anything real.
- Strands agent and the replay evaluation are stretch goals.
