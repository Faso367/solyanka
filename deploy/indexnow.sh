#!/usr/bin/env bash
# Пуш-индексация: IndexNow (Яндекс/Bing) + пинг sitemap. Запускать СРАЗУ после
# первого деплоя — переобход push-driven и даёт фору по индексации к моменту,
# когда мы включим allowlist-эшелон.
set -euo pipefail
DOMAIN="${DOMAIN:-stroyzavod.com}"
KEY="${INDEXNOW_KEY:-}"              # 32+ hex; файл https://$DOMAIN/$KEY.txt = $KEY

if [ -z "$KEY" ]; then
  echo "INDEXNOW_KEY не задан. Сгенерировать: openssl rand -hex 16"
  echo "Затем положить в site/dist/<key>.txt строку с этим же ключом и передеплоить."
  exit 1
fi

# список URL из sitemap
URLS=$(curl -s "https://$DOMAIN/sitemap.xml" | grep -oE '<loc>[^<]+' | sed 's/<loc>//')
BODY=$(python3 - "$DOMAIN" "$KEY" <<'PY'
import sys, json
host, key = sys.argv[1], sys.argv[2]
import urllib.request
sm = urllib.request.urlopen(f"https://{host}/sitemap.xml").read().decode()
import re
urls = re.findall(r"<loc>([^<]+)", sm)
print(json.dumps({"host": host, "key": key,
                  "keyLocation": f"https://{host}/{key}.txt",
                  "urlList": urls}))
PY
)

echo "==> IndexNow (Яндекс)"
curl -s -X POST "https://yandex.com/indexnow" \
  -H 'Content-Type: application/json' --data "$BODY" -o /dev/null -w '  %{http_code}\n'

echo "==> IndexNow (Bing)"
curl -s -X POST "https://www.bing.com/indexnow" \
  -H 'Content-Type: application/json' --data "$BODY" -o /dev/null -w '  %{http_code}\n'

echo "==> ping sitemap (Яндекс.Вебмастер также добавить домен вручную)"
curl -s -o /dev/null -w '  yandex ping %{http_code}\n' \
  "https://webmaster.yandex.ru/ping?sitemap=https://$DOMAIN/sitemap.xml" || true
echo "готово. Не забудь: Яндекс.Вебмастер -> добавить сайт -> переобход страниц."
