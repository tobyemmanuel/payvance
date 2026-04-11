"""
app/core/jobs/tasks.py — Celery background tasks.

Tasks cover:
  - Sending emails asynchronously
  - Processing recurring bill payments
  - Sending transaction notifications
  - Cleaning expired tokens
"""

import logging
from datetime import datetime, timedelta

from app.core.jobs.celery_app import celery

logger = logging.getLogger(__name__)


# ── Email Tasks ───────────────────────────────────────────────────────────────

@celery.task(bind=True, max_retries=3, default_retry_delay=60)
def send_email_task(self, to_email, subject, template_name, context=None):
    """Send an email in the background with auto-retry on failure."""
    try:
        from app.core.email.service import send_email
        send_email(to_email, subject, template_name, context or {})
        logger.info(f"Email sent to {to_email}")
    except Exception as exc:
        logger.error(f"Email task failed: {exc}")
        raise self.retry(exc=exc)


@celery.task
def send_transaction_alert_task(user_id, transaction_id):
    """Send a transaction alert email to the user."""
    from app.models.user import User
    from app.models.transaction import Transaction
    from app.core.email.service import send_transaction_alert

    user = User.query.get(user_id)
    txn  = Transaction.query.get(transaction_id)
    if user and txn:
        send_transaction_alert(user, txn)


# ── Recurring Bills Task ──────────────────────────────────────────────────────

@celery.task
def process_recurring_bills():
    """
    Scheduled task: find all active recurring bills due for execution and pay them.
    Runs via Celery Beat — configure schedule in celery_beat_schedule below.
    """
    from app import db
    from app.models.bill import RecurringBill
    from app.services.billing_service import execute_bill_payment
    from dateutil.relativedelta import relativedelta

    now  = datetime.utcnow()
    due  = RecurringBill.query.filter(
        RecurringBill.is_active == True,
        RecurringBill.next_run_at <= now,
    ).all()

    for bill in due:
        try:
            execute_bill_payment(bill)

            # Advance next_run_at based on frequency
            if bill.frequency == "daily":
                bill.next_run_at += timedelta(days=1)
            elif bill.frequency == "weekly":
                bill.next_run_at += timedelta(weeks=1)
            elif bill.frequency == "monthly":
                bill.next_run_at = bill.next_run_at + relativedelta(months=1)

            bill.last_run_at = now
            db.session.commit()
            logger.info(f"Recurring bill {bill.id} processed for user {bill.user_id}")
        except Exception as exc:
            logger.error(f"Failed recurring bill {bill.id}: {exc}")
            db.session.rollback()


# ── Token Cleanup Task ────────────────────────────────────────────────────────

@celery.task
def cleanup_expired_tokens():
    """Remove expired password-reset tokens from the DB."""
    from app import db
    from app.models.user import User

    expired = User.query.filter(
        User.password_reset_expires != None,
        User.password_reset_expires < datetime.utcnow(),
    ).all()

    for user in expired:
        user.password_reset_token   = None
        user.password_reset_expires = None

    db.session.commit()
    logger.info(f"Cleaned {len(expired)} expired password reset tokens.")


# ── Loan Overdue Check ────────────────────────────────────────────────────────

@celery.task
def flag_overdue_loans():
    """Mark loans past their due date as 'defaulted'."""
    from app import db
    from app.models.loan import Loan

    overdue = Loan.query.filter(
        Loan.status == "disbursed",
        Loan.due_date < datetime.utcnow(),
    ).all()

    for loan in overdue:
        loan.status = "defaulted"

    db.session.commit()
    logger.info(f"Flagged {len(overdue)} overdue loans as defaulted.")


# ── Celery Beat Schedule ──────────────────────────────────────────────────────

celery.conf.beat_schedule = {
    "process-recurring-bills-every-hour": {
        "task":     "app.core.jobs.tasks.process_recurring_bills",
        "schedule": 3600,  # every hour
    },
    "cleanup-expired-tokens-daily": {
        "task":     "app.core.jobs.tasks.cleanup_expired_tokens",
        "schedule": 86400,  # every 24 hours
    },
    "flag-overdue-loans-daily": {
        "task":     "app.core.jobs.tasks.flag_overdue_loans",
        "schedule": 86400,
    },
}
