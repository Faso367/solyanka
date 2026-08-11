#!/usr/bin/env bash
# Обновляет geo-диапазоны проверенных краулеров из официальных JSON вендоров и
# пересобирает секции для waf-maps.conf. Запускать по крону (раз в сутки).
set -euo pipefail
OUT="${1:-$(dirname "$0")/angie/crawler-ips.generated.conf}"

emit() { # $1 = метка, $2 = url json, $3 = jq-путь до массива префиксов
  echo "    # --- $1 ($2) ---"
  curl -s "$2" | python3 - "$3" <<'PY' || true
import sys, json
data = json.load(sys.stdin)
path = sys.argv[1].split('.')
cur = data
for p in path:
    cur = cur.get(p, []) if isinstance(cur, dict) else cur
for e in cur:
    cidr = e.get('ipv4Prefix') or e.get('ipv6Prefix') or e.get('cidr') or ''
    if cidr:
        print(f"    {cidr} 1;")
PY
}

{
  echo "# СГЕНЕРИРОВАНО $(date -u +%FT%TZ) — не редактировать руками."
  echo "geo \$ip_verified_bot {"
  echo "    default 0;"
  emit "Googlebot"  "https://developers.google.com/static/search/apis/ipranges/googlebot.json" "prefixes"
  emit "Bingbot"    "https://www.bing.com/toolbox/bingbot.json" "prefixes"
  emit "OpenAI-SearchBot" "https://openai.com/searchbot.json" "prefixes"
  emit "OpenAI-GPTBot"    "https://openai.com/gptbot.json" "prefixes"
  emit "ChatGPT-User"     "https://openai.com/chatgpt-user.json" "prefixes"
  emit "Anthropic ClaudeBot" "https://www.anthropic.com/claudebot.json" "prefixes"
  echo "    127.0.0.1/32 1;"
  echo "    10.0.0.0/8   1;"
  echo "}"
} > "$OUT"

echo "записано -> $OUT"
echo "Подключить в waf-maps.conf вместо ручной секции geo, затем: angie -t && systemctl reload angie"
