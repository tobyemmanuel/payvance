"""
app/models/loan.py — Loan application and repayment tracking.
"""

import uuid
from datetime import datetime
from app import db


class Loan(db.Model):
    __tablename__ = "loans"

    id          = db.Column(db.String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    user_id     = db.Column(db.String(36), db.ForeignKey("users.id"), nullable=False)
    account_id  = db.Column(db.String(36), db.ForeignKey("accounts.id"), nullable=False)

    amount_requested = db.Column(db.Numeric(18, 2), nullable=False)
    amount_approved  = db.Column(db.Numeric(18, 2), nullable=True)
    amount_disbursed = db.Column(db.Numeric(18, 2), nullable=True)
    amount_repaid    = db.Column(db.Numeric(18, 2), default=0.00)
    outstanding      = db.Column(db.Numeric(18, 2), nullable=True)

    interest_rate    = db.Column(db.Numeric(5, 2), default=5.00)   # % per month
    tenure_months    = db.Column(db.Integer, nullable=False)
    purpose          = db.Column(db.Text, nullable=True)

    status           = db.Column(db.String(30), default="pending")
    # pending | approved | rejected | disbursed | repaid | defaulted

    approved_by   = db.Column(db.String(36), nullable=True)  # admin user id
    approved_at   = db.Column(db.DateTime, nullable=True)
    disbursed_at  = db.Column(db.DateTime, nullable=True)
    due_date      = db.Column(db.DateTime, nullable=True)

    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    user    = db.relationship("User", back_populates="loans")
    account = db.relationship("Account")

    def __repr__(self):
        return f"<Loan {self.id[:8]} {self.status} {self.amount_requested}>"
