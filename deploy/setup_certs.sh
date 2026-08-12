#!/bin/bash
sudo mkdir -p /etc/letsencrypt/live/stroevik.ru
sudo openssl req -x509 -nodes -days 1 -newkey rsa:2048 \
  -keyout /etc/letsencrypt/live/stroevik.ru/privkey.pem \
  -out /etc/letsencrypt/live/stroevik.ru/fullchain.pem \
  -subj "/CN=stroevik.ru"
