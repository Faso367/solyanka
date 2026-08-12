#!/usr/bin/env bash
# Развёртывание «Строевика» на VPS с Angie.
# Использование:
#   SSH_USER=root SSH_HOST=111.88.146.39 DOMAIN=stroyzavod.com ./deploy.sh
# Ключ по умолчанию ~/.ssh/stroevik_vps (переопределяется SSH_KEY).
set -euo pipefail

SSH_USER="${SSH_USER:-root}"
SSH_HOST="${SSH_HOST:-111.88.146.39}"
SSH_KEY="${SSH_KEY:-$HOME/.ssh/stroevik_vps}"
DOMAIN="${DOMAIN:-stroyzavod.com}"
ECHELON="${ECHELON:-allowlist}"          # allowlist | default
HERE="$(cd "$(dirname "$0")/.." && pwd)"

SSH="ssh -i $SSH_KEY -o StrictHostKeyChecking=accept-new"
SCP="scp -i $SSH_KEY -o StrictHostKeyChecking=accept-new"

echo "==> 1/6 сборка статики (base=https://$DOMAIN)"
STROEVIK_BASE_URL="https://$DOMAIN" /usr/bin/python3 "$HERE/site/build.py"

echo "==> 2/6 создаю каталоги на сервере"
$SSH "$SSH_USER@$SSH_HOST" "mkdir -p /var/www/stroevik /var/www/acme /etc/angie/stroevik"

echo "==> 3/6 заливаю сайт"
rsync -az --delete -e "$SSH" "$HERE/site/dist/" "$SSH_USER@$SSH_HOST:/var/www/stroevik/"

echo "==> 4/6 заливаю конфиги Angie (эшелон: $ECHELON)"
$SCP "$HERE/deploy/angie/stroevik.conf"     "$SSH_USER@$SSH_HOST:/etc/angie/stroevik/"
$SCP "$HERE/deploy/angie/waf-maps.conf"      "$SSH_USER@$SSH_HOST:/etc/angie/stroevik/"
$SCP "$HERE/deploy/angie/waf-default.conf"   "$SSH_USER@$SSH_HOST:/etc/angie/stroevik/"
$SCP "$HERE/deploy/angie/waf-allowlist.conf" "$SSH_USER@$SSH_HOST:/etc/angie/stroevik/"
# выбрать эшелон в location /
$SSH "$SSH_USER@$SSH_HOST" "sed -i \
  -e 's#include .*/waf-.*\.conf;#include /etc/angie/stroevik/waf-$ECHELON.conf;#' \
  /etc/angie/stroevik/stroevik.conf || true"

echo "==> 5/6 подключаю site + http-maps, проверяю и перечитываю"
$SSH "$SSH_USER@$SSH_HOST" bash -s <<'REMOTE'
set -e
# site config
ln -sf /etc/angie/stroevik/stroevik.conf /etc/angie/http.d/stroevik.conf 2>/dev/null || \
ln -sf /etc/angie/stroevik/stroevik.conf /etc/angie/sites-enabled/stroevik.conf 2>/dev/null || \
cp /etc/angie/stroevik/stroevik.conf /etc/angie/conf.d/stroevik.conf
# http-level maps: подключить в http{} один раз
CONF=/etc/angie/angie.conf
if ! grep -q 'stroevik/waf-maps.conf' "$CONF"; then
  sed -i '0,/^http {/{s#^http {#http {\n    include /etc/angie/stroevik/waf-maps.conf;#}' "$CONF" || true
fi
angie -t
systemctl reload angie || service angie reload
REMOTE

echo "==> 6/6 сертификат Let's Encrypt (если ещё нет)"
$SSH "$SSH_USER@$SSH_HOST" "command -v certbot >/dev/null && \
  certbot certonly --webroot -w /var/www/acme -d $DOMAIN -d www.$DOMAIN \
  --non-interactive --agree-tos -m admin@$DOMAIN --keep-until-expiring || \
  echo 'certbot не установлен — поставить: apt-get install -y certbot'"

echo "==> проверка"
for path in / /robots.txt /sitemap.xml /gazoblok/; do
  code=$(curl -s -o /dev/null -w '%{http_code}' "https://$DOMAIN$path" || echo ERR)
  echo "  $path -> $code"
done
echo "готово."
