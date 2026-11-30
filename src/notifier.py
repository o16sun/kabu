import os
import smtplib
from email.mime.text import MIMEText
import requests


def send_line(message: str) -> bool:
    token = os.getenv("LINE_CHANNEL_ACCESS_TOKEN", "").strip()
    target_id = os.getenv("LINE_TARGET_ID", "").strip()
    if not token or not target_id:
        return False

    url = "https://api.line.me/v2/bot/message/push"
    headers = {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json",
    }
    payload = {
        "to": target_id,
        "messages": [{"type": "text", "text": message[:4900]}],
    }
    try:
        res = requests.post(url, headers=headers, json=payload, timeout=15)
        return 200 <= res.status_code < 300
    except requests.RequestException:
        return False


def send_email(subject: str, body: str) -> bool:
    host = os.getenv("SMTP_HOST", "").strip()
    port_raw = os.getenv("SMTP_PORT", "587").strip()
    user = os.getenv("SMTP_USER", "").strip()
    password = os.getenv("SMTP_PASS", "").strip()
    mail_to = os.getenv("MAIL_TO", "").strip()
    if not all([host, user, password, mail_to]):
        return False

    try:
        port = int(port_raw)
        msg = MIMEText(body, "plain", "utf-8")
        msg["Subject"] = subject
        msg["From"] = user
        msg["To"] = mail_to

        with smtplib.SMTP(host, port, timeout=20) as server:
            server.starttls()
            server.login(user, password)
            server.send_message(msg)
        return True
    except Exception:
        return False


def notify_candidates(title: str, body: str) -> str:
    full_text = f"{title}\n\n{body}"
    if send_line(full_text):
        return "line"
    if send_email(title, body):
        return "email"
    raise RuntimeError("LINE・メールともに送信に失敗しました。GitHub Secretsを確認してください。")
