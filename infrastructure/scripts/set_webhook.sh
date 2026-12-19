#!/usr/bin/env bash
# usage: scripts/set_webhook.sh <BOT_TOKEN> <WEBHOOK_URL> <WEBHOOK_SECRET>
set -euo pipefail
curl -sS "https://api.telegram.org/bot$1/setWebhook" \
  -d "url=$2" -d "secret_token=$3" -d 'allowed_updates=["message","callback_query"]'
