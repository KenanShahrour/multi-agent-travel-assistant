import os
import logging

from sendgrid import SendGridAPIClient
from sendgrid.helpers.mail import Mail

logger = logging.getLogger("sendgrid_emailer")
logger.setLevel(logging.INFO)


def send_email(to_email: str, subject: str, body: str) -> dict:
    """
    Sends an email via SendGrid.
    Returns a dict with status_code and (optionally) response body.
    Raises on missing env or non-2xx responses so you can see failures immediately.
    """
    api_key = os.getenv("SENDGRID_API_KEY")
    from_email = os.getenv("SENDGRID_FROM_EMAIL") or os.getenv("FROM_EMAIL")  # support either name
    sandbox = (os.getenv("SENDGRID_SANDBOX_MODE", "false").strip().lower() == "true")

    if not api_key:
        raise RuntimeError("SENDGRID_API_KEY is not set")
    if not from_email:
        raise RuntimeError("SENDGRID_FROM_EMAIL (or FROM_EMAIL) is not set")

    message = Mail(
        from_email=from_email,
        to_emails=to_email,
        subject=subject,
        plain_text_content=body,
    )

    # If sandbox mode is enabled, SendGrid accepts but does NOT deliver.
    if sandbox:
        try:
            message.mail_settings = message.mail_settings or {}
            # sendgrid's helper objects differ by version; easiest is:
            from sendgrid.helpers.mail import MailSettings, SandBoxMode
            message.mail_settings = MailSettings(sandbox_mode=SandBoxMode(enable=True))
        except Exception as e:
            logger.warning("Could not enable sandbox mode setting: %s", e)

    try:
        sg = SendGridAPIClient(api_key)
        resp = sg.send(message)

        logger.info(
            "SendGrid response: status=%s headers=%s",
            resp.status_code,
            dict(resp.headers) if getattr(resp, "headers", None) else None,
        )

        # SendGrid success is usually 202 Accepted
        if resp.status_code < 200 or resp.status_code >= 300:
            # resp.body can contain details depending on SDK version
            body_text = getattr(resp, "body", None)
            raise RuntimeError(f"SendGrid failed: status={resp.status_code} body={body_text}")

        return {
            "status_code": resp.status_code,
            "sandbox": sandbox,
            "from_email": from_email,
            "to_email": to_email,
        }

    except Exception as e:
        logger.exception("SendGrid send failed: %s", e)
        raise