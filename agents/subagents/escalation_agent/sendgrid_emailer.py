from __future__ import annotations

import os
from sendgrid import SendGridAPIClient
from sendgrid.helpers.mail import Mail


def send_email(to_email: str, subject: str, body: str) -> None:
    api_key = os.getenv("SENDGRID_API_KEY")
    from_email = os.getenv("SENDGRID_FROM_EMAIL")

    if not api_key:
        raise RuntimeError("SENDGRID_API_KEY not set in .env")

    if not from_email:
        raise RuntimeError("SENDGRID_FROM_EMAIL not set in .env")

    message = Mail(
        from_email=from_email,
        to_emails=to_email,
        subject=subject,
        plain_text_content=body,
    )

    sg = SendGridAPIClient(api_key)
    response = sg.send(message)

    if response.status_code >= 400:
        raise RuntimeError(f"SendGrid error: {response.status_code} {response.body}")