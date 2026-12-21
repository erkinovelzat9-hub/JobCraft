"""Отправка e-mail и SMS.

Если SMTP_HOST (или SMS_GATEWAY_URL) не задан, сообщение пишется в журнал
и в OUTBOX — так удобно разрабатывать и тестировать без почтового сервера.
"""
import json
import logging
import smtplib
import ssl
import urllib.request
from collections import deque
from email.message import EmailMessage

from app import config

log = logging.getLogger("jobcraft.messaging")

# Последние сообщения (для разработки и тестов)
OUTBOX: deque[dict] = deque(maxlen=200)


def send_email(to: str | None, subject: str, body: str) -> bool:
    if not to:
        return False
    OUTBOX.append({"channel": "email", "to": to, "subject": subject, "body": body})
    if not config.SMTP_HOST:
        log.info("E-mail (SMTP не настроен) для %s: %s\n%s", to, subject, body)
        return True
    msg = EmailMessage()
    msg["From"] = config.SMTP_FROM
    msg["To"] = to
    msg["Subject"] = subject
    msg.set_content(body)
    try:
        if config.SMTP_SSL:
            server = smtplib.SMTP_SSL(config.SMTP_HOST, config.SMTP_PORT, context=ssl.create_default_context(), timeout=15)
        else:
            server = smtplib.SMTP(config.SMTP_HOST, config.SMTP_PORT, timeout=15)
        with server:
            if config.SMTP_STARTTLS and not config.SMTP_SSL:
                server.starttls(context=ssl.create_default_context())
            if config.SMTP_USER:
                server.login(config.SMTP_USER, config.SMTP_PASSWORD)
            server.send_message(msg)
        return True
    except Exception:  # письмо не должно ломать основной сценарий
        log.exception("Не удалось отправить письмо на %s", to)
        return False


def send_sms(to: str | None, text: str) -> bool:
    """Отправить SMS через HTTP-шлюз: POST {"to": ..., "text": ...} с токеном в заголовке."""
    if not to:
        return False
    OUTBOX.append({"channel": "sms", "to": to, "body": text})
    if not config.SMS_GATEWAY_URL:
        log.info("SMS (шлюз не настроен) для %s: %s", to, text)
        return True
    req = urllib.request.Request(
        config.SMS_GATEWAY_URL,
        data=json.dumps({"to": to, "text": text}).encode(),
        headers={"Content-Type": "application/json", "Authorization": f"Bearer {config.SMS_GATEWAY_TOKEN}"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            return 200 <= resp.status < 300
    except Exception:
        log.exception("Не удалось отправить SMS на %s", to)
        return False
