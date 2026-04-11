"""
app/models/transaction.py — All money movement (debit/credit) records.
"""

import uuid
from datetime import datetime
from app import db


class Transaction(db.Model):
    __tablename__ = "transactions"

    id          = db.Column(db.String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    reference   = db.Column(db.String(100), unique=True, nullable=False, index=True)
    account_id  = db.Column(db.String(36), db.ForeignKey("accounts.id"), nullable=False)

    # Transaction type
    type        = db.Column(db.String(50), nullable=False)
    # e.g. transfer_debit, transfer_credit, airtime, bill, loan_disbursement,
    #      loan_repayment, card_debit, payroll, admin_topup, fee, vat

    amount      = db.Column(db.Numeric(18, 2), nullable=False)
    fee         = db.Column(db.Numeric(18, 2), default=0.00)
    vat         = db.Column(db.Numeric(18, 2), default=0.00)
    total       = db.Column(db.Numeric(18, 2), nullable=False)  # amount + fee + vat

    currency    = db.Column(db.String(10), default="NGN")
    direction   = db.Column(db.String(10), nullable=False)  # "debit" | "credit"

    balance_before = db.Column(db.Numeric(18, 2), nullable=True)
    balance_after  = db.Column(db.Numeric(18, 2), nullable=True)

    status      = db.Column(db.String(20), default="success")  # success | pending | failed | reversed

    # Counterparty info (for transfers)
    counterparty_account = db.Column(db.String(20), nullable=True)
    counterparty_name    = db.Column(db.String(255), nullable=True)
    counterparty_bank    = db.Column(db.String(255), nullable=True)

    description  = db.Column(db.Text, nullable=True)
    narration    = db.Column(db.Text, nullable=True)
    metadata     = db.Column(db.JSON, nullable=True)     # extra data (e.g. airtime network)
    ip_address   = db.Column(db.String(50), nullable=True)

    created_at   = db.Column(db.DateTime, default=datetime.utcnow, index=True)
    updated_at   = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    # ── Relationships ─────────────────────────────
    account = db.relationship("Account", back_populates="transactions")

    def __repr__(self):
        return f"<Transaction {self.reference} {self.direction} {self.amount}>"
