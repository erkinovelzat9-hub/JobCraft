#!/bin/sh
# Самоподписанный сертификат для локального запуска по HTTPS (браузер покажет предупреждение).
# Для боевого сервера используйте Let's Encrypt — см. docs/admin-guide.md.
set -e
DIR="$(cd "$(dirname "$0")" && pwd)"
NAME="${1:-localhost}"
openssl req -x509 -nodes -newkey rsa:2048 -days 365 \
  -keyout "$DIR/privkey.pem" -out "$DIR/fullchain.pem" \
  -subj "/CN=$NAME" -addext "subjectAltName=DNS:$NAME,DNS:localhost,IP:127.0.0.1"
chmod 600 "$DIR/privkey.pem"
echo "Сертификат создан: $DIR/fullchain.pem"
