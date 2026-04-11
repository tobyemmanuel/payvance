"""
app/models/bill.py — One-off bill payments and recurring bill subscriptions.
"""

import uuid
from datetime import datetime
from app import db


class BillPayment(db.Model):
    """Single bill payment record (electricity, internet, TV, etc.)."""
    __tablename__ = "bill_payments"

    id          = db.Column(db.String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    user_id     = db.Column(db.String(36), db.ForeignKey("users.id"), nullable=False)
    account_id  = db.Column(db.String(36), db.ForeignKey("accounts.id"), nullable=False)
    reference   = db.Column(db.String(100), unique=True, nullable=False)

    biller_name  = db.Column(db.String(100), nullable=False)  # e.g. "DSTV", "AEDC"
    biller_code  = db.Column(db.String(50), nullable=True)
    category     = db.Column(db.String(50), nullable=False)   # electricity | tv | internet | water
    customer_id  = db.Column(db.String(100), nullable=False)  # meter number / smartcard / etc.
    amount       = db.Column(db.Numeric(18, 2), nullable=False)
    fee          = db.Column(db.Numeric(18, 2), default=0.00)
    vat          = db.Column(db.Numeric(18, 2), default=0.00)

    status       = db.Column(db.String(20), default="success")
    token        = db.Column(db.String(255), nullable=True)  # electricity token (mocked)
    response_data = db.Column(db.JSON, nullable=True)

    created_at   = db.Column(db.DateTime, default=datetime.utcnow)

    def __repr__(self):
        return f"<BillPayment {self.biller_name} {self.amount}>"


class RecurringBill(db.Model):
    """Scheduled / recurring bill payment."""
    __tablename__ = "recurring_bills"

    id          = db.Column(db.String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    user_id     = db.Column(db.String(36), db.ForeignKey("users.id"), nullable=False)
    account_id  = db.Column(db.String(36), db.ForeignKey("accounts.id"), nullable=False)

    biller_name  = db.Column(db.String(100), nullable=False)
    biller_code  = db.Column(db.String(50), nullable=True)
    category     = db.Column(db.String(50), nullable=False)
    customer_id  = db.Column(db.String(100), nullable=False)
    amount       = db.Column(db.Numeric(18, 2), nullable=False)
    frequency    = db.Column(db.String(20), nullable=False)   # daily | weekly | monthly
    next_run_at  = db.Column(db.DateTime, nullable=False)
    last_run_at  = db.Column(db.DateTime, nullable=True)
    is_active    = db.Column(db.Boolean, default=True)

    created_at   = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at   = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    def __repr__(self):
        return f"<RecurringBill {self.biller_name} every {self.frequency}>"
