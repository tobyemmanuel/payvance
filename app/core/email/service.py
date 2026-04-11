"""
app/core/email/service.py — Email service with SMTP / Resend toggle.

Switch providers via the EMAIL_PROVIDER env var:
  EMAIL_PROVIDER=smtp    → uses SMTP_HOST / SMTP_USER / SMTP_PASSWORD
  EMAIL_PROVIDER=resend  → uses RESEND_API_KEY
"""

import smtplib
import logging
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart

from flask import current_app, render_template

logger = logging.getLogger(__name__)


# ── Internal send helpers ─────────────────────────────────────────────────────

def _send_via_smtp(to_email, subject, html_body, text_body=None):
    cfg = current_app.config
    msg = MIMEMultipart("alternative")
    msg["Subject"] = subject
    msg["From"]    = f"{cfg['EMAIL_FROM_NAME']} <{cfg['EMAIL_FROM']}>"
    msg["To"]      = to_email

    if text_body:
        msg.attach(MIMEText(text_body, "plain"))
    msg.attach(MIMEText(html_body, "html"))

    with smtplib.SMTP(cfg["SMTP_HOST"], cfg["SMTP_PORT"]) as server:
        server.ehlo()
        server.starttls()
        server.login(cfg["SMTP_USER"], cfg["SMTP_PASSWORD"])
        server.sendmail(cfg["EMAIL_FROM"], to_email, msg.as_string())

    logger.info(f"[SMTP] Email sent to {to_email}: {subject}")


def _send_via_resend(to_email, subject, html_body, text_body=None):
    import resend as resend_sdk
    cfg = current_app.config

    resend_sdk.api_key = cfg["RESEND_API_KEY"]
    params = {
        "from":    f"{cfg['EMAIL_FROM_NAME']} <{cfg['EMAIL_FROM']}>",
        "to":      [to_email],
        "subject": subject,
        "html":    html_body,
    }
    if text_body:
        params["text"] = text_body

    resp = resend_sdk.Emails.send(params)
    logger.info(f"[Resend] Email sent to {to_email}: {resp}")


# ── Public API ────────────────────────────────────────────────────────────────

def send_email(to_email, subject, template_name, context=None):
    """
    Render a Jinja2 email template and dispatch it via the configured provider.

    :param to_email:      Recipient address
    :param subject:       Email subject line
    :param template_name: Template file under app/templates/email/ (without extension)
    :param context:       Dict of variables passed to the template
    """
    context = context or {}
    html_body  = render_template(f"email/{template_name}.html",  **context)

    # Plain text fallback (optional — template may not exist, that's fine)
    try:
        text_body = render_template(f"email/{template_name}.txt", **context)
    except Exception:
        text_body = None

    provider = current_app.config.get("EMAIL_PROVIDER", "smtp").lower()

    try:
        if provider == "resend":
            _send_via_resend(to_email, subject, html_body, text_body)
        else:
            _send_via_smtp(to_email, subject, html_body, text_body)
    except Exception as exc:
        # Log but don't crash the request — email is usually best-effort
        logger.error(f"Failed to send email to {to_email}: {exc}")
        raise


# ── Convenience senders ───────────────────────────────────────────────────────

def send_welcome_email(user):
    send_email(
        user.email,
        "Welcome to Payvance 🎉",
        "welcome",
        {"user": user},
    )


def send_verification_email(user, token):
    send_email(
        user.email,
        "Verify your Payvance email",
        "verify_email",
        {"user": user, "token": token},
    )


def send_password_reset_email(user, token):
    send_email(
        user.email,
        "Reset your Payvance password",
        "password_reset",
        {"user": user, "token": token},
    )


def send_transaction_alert(user, transaction):
    send_email(
        user.email,
        f"Transaction Alert: {transaction.direction.title()} of {transaction.currency} {transaction.amount:,.2f}",
        "transaction_alert",
        {"user": user, "txn": transaction},
    )


def send_suspension_email(user, reason):
    send_email(
        user.email,
        "Your Payvance account has been suspended",
        "account_suspended",
        {"user": user, "reason": reason},
    )


def send_loan_status_email(user, loan):
    send_email(
        user.email,
        f"Loan Application {loan.status.title()} — Payvance",
        "loan_status",
        {"user": user, "loan": loan},
    )


def send_2fa_otp_email(user, otp):
    """Fallback: send OTP via email when authenticator app is not set up."""
    send_email(
        user.email,
        "Your Payvance OTP Code",
        "otp_email",
        {"user": user, "otp": otp},
    )
