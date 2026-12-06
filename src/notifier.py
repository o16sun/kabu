import os
import smtplib
from email.mime.text import MIMEText
import requests


def send_line(text: str) -> bool:
    token = os.getenv("LINE_CHANNEL_ACCESS_TOKEN", "").strip()
    target_id = os.getenv("LINE_TARGET_ID", "").strip()
    if not token or not target_id:
        return False

    try:
        resp = requests.post(
            "https://api.line.me/v2/bot/message/push",
            headers={
                "Authorization": f"Bearer {token}",
                "Content-Type": "application/json",
            },
            json={
                "to": target_id,
                "messages": [{"type": "text", "text": text[:4900]}],
            },
            timeout=20,
        )
        return 200 <= resp.status_code < 300
    except Exception as e:
        print(f"LINE送信エラー詳細: {type(e).__name__}: {e}")
        return False


def send_email(subject: str, body: str) -> bool:
    host = os.getenv("SMTP_HOST", "").strip()
    port_raw = os.getenv("SMTP_PORT", "").strip()
    user = os.getenv("SMTP_USER", "").strip()
    password = os.getenv("SMTP_PASS", "").strip()
    mail_to = os.getenv("MAIL_TO", "").strip()

    if not all([host, port_raw, user, password, mail_to]):
        print("メール設定不足: SMTP_HOST / SMTP_PORT / SMTP_USER / SMTP_PASS / MAIL_TO を確認してください。")
        return False

    try:
        port = int(port_raw)
        msg = MIMEText(body, "plain", "utf-8")
        msg["Subject"] = subject
        msg["From"] = user
        msg["To"] = mail_to

        if port == 465:
            with smtplib.SMTP_SSL(host, port, timeout=20) as server:
                server.ehlo()
                server.login(user, password)
                server.send_message(msg)
        else:
            with smtplib.SMTP(host, port, timeout=20) as server:
                server.ehlo()
                server.starttls()
                server.ehlo()
                server.login(user, password)
                server.send_message(msg)
        return True
    except Exception as e:
        print(f"メール送信エラー詳細: {type(e).__name__}: {e}")
        return False


def notify_candidates(title: str, body: str) -> str:
    full_text = f"{title}\n\n{body}"
    if send_line(full_text):
        return "line"
    if send_email(title, body):
        return "email"
    raise RuntimeError("LINE・メールともに送信に失敗しました。GitHub Secretsを確認してください。")
