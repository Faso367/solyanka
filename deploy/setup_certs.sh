#!/bin/bash
# Запасной самоподписанный сертификат — путь совпадает с ssl_certificate в
# stroevik.conf. Нужен ТОЛЬКО чтобы Angie стартовал, пока certbot не выпустил
# боевой сертификат. Как DNS домена указывает на сервер — запусти deploy.sh,
# certbot заменит это на настоящий Let's Encrypt.
DOMAIN="${DOMAIN:-stroyzavod.com}"
sudo mkdir -p /etc/letsencrypt/live/$DOMAIN
sudo openssl req -x509 -nodes -days 2 -newkey rsa:2048 \
  -keyout /etc/letsencrypt/live/$DOMAIN/privkey.pem \
  -out /etc/letsencrypt/live/$DOMAIN/fullchain.pem \
  -subj "/CN=$DOMAIN"
