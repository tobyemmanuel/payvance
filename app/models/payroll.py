"""
app/models/payroll.py — Payroll batch payments.
"""

import uuid
from datetime import datetime
from app import db


class PayrollBatch(db.Model):
    __tablename__ = "payroll_batches"

    id          = db.Column(db.String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    user_id     = db.Column(db.String(36), db.ForeignKey("users.id"), nullable=False)
    account_id  = db.Column(db.String(36), db.ForeignKey("accounts.id"), nullable=False)
    name        = db.Column(db.String(255), nullable=False)  # e.g. "July 2024 Payroll"
    total_amount = db.Column(db.Numeric(18, 2), nullable=False)
    total_fee    = db.Column(db.Numeric(18, 2), default=0.00)
    status       = db.Column(db.String(20), default="pending")  # pending | processing | completed | failed
    processed_at = db.Column(db.DateTime, nullable=True)
    created_at   = db.Column(db.DateTime, default=datetime.utcnow)

    items = db.relationship("PayrollItem", back_populates="batch", cascade="all, delete-orphan")

    def __repr__(self):
        return f"<PayrollBatch {self.name} {self.status}>"


class PayrollItem(db.Model):
    __tablename__ = "payroll_items"

    id          = db.Column(db.String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    batch_id    = db.Column(db.String(36), db.ForeignKey("payroll_batches.id"), nullable=False)
    employee_name    = db.Column(db.String(255), nullable=False)
    account_number   = db.Column(db.String(20), nullable=False)
    bank_name        = db.Column(db.String(255), nullable=False)
    amount           = db.Column(db.Numeric(18, 2), nullable=False)
    status           = db.Column(db.String(20), default="pending")
    transaction_ref  = db.Column(db.String(100), nullable=True)

    batch = db.relationship("PayrollBatch", back_populates="items")
