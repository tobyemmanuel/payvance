"""
app/models/account.py — Bank account model (mocked account numbers).
"""

import uuid
import random
import string
from datetime import datetime
from app import db


def generate_account_number():
    """Generate a mock 10-digit NUBAN-style account number."""
    return "".join(random.choices(string.digits, k=10))


class Account(db.Model):
    __tablename__ = "accounts"

    id             = db.Column(db.String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    user_id        = db.Column(db.String(36), db.ForeignKey("users.id"), nullable=False)
    account_number = db.Column(db.String(20), unique=True, nullable=False, default=generate_account_number)
    account_name   = db.Column(db.String(255), nullable=False)
    account_type   = db.Column(db.String(50), default="savings")  # savings | current | payroll
    currency       = db.Column(db.String(10), default="NGN")
    balance        = db.Column(db.Numeric(18, 2), default=0.00)
    ledger_balance = db.Column(db.Numeric(18, 2), default=0.00)  # includes pending
    is_active      = db.Column(db.Boolean, default=True)
    is_frozen      = db.Column(db.Boolean, default=False)
    tier           = db.Column(db.Integer, default=1)  # KYC tier 1 / 2 / 3

    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    # ── Relationships ─────────────────────────────
    user         = db.relationship("User", back_populates="accounts")
    transactions = db.relationship("Transaction", back_populates="account", cascade="all, delete-orphan")

    def __repr__(self):
        return f"<Account {self.account_number} [{self.currency} {self.balance}]>"
