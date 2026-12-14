"""Side-effecting services: refunds (payment gateway stub) and email (SMTP -> MailHog locally)."""
from __future__ import annotations

import os
import smtplib
import uuid
from email.message import EmailMessage

SENT: list[tuple[str, str]] = []


def issue_refund(order_id: str, amount: float) -> str:
    # Replace with the payment gateway's refund API (Razorpay/Stripe/...) using an idempotency key = order_id
    return f"RF-{order_id}-{uuid.uuid4().hex[:6].upper()}"


def send_email(to: str, body: str, subject: str = "Update on your return") -> None:
    SENT.append((to, body))
    host = os.getenv("SMTP_HOST")
    if not host:
        return
    msg = EmailMessage()
    msg["From"], msg["To"], msg["Subject"] = os.getenv("MAIL_FROM", "returns@shop.example"), to, subject
    msg.set_content(body)
    with smtplib.SMTP(host, int(os.getenv("SMTP_PORT", "1025"))) as s:
        s.send_message(msg)
