"""
app/models/beneficiary.py — Saved transfer recipients.
"""

import uuid
from datetime import datetime
from app import db


class Beneficiary(db.Model):
    __tablename__ = "beneficiaries"

    id             = db.Column(db.String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    user_id        = db.Column(db.String(36), db.ForeignKey("users.id"), nullable=False)
    account_number = db.Column(db.String(20), nullable=False)
    account_name   = db.Column(db.String(255), nullable=False)
    bank_name      = db.Column(db.String(255), nullable=False)
    bank_code      = db.Column(db.String(20), nullable=True)
    nickname       = db.Column(db.String(100), nullable=True)
    is_favorite    = db.Column(db.Boolean, default=False)

    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    user = db.relationship("User", back_populates="beneficiaries")

    def __repr__(self):
        return f"<Beneficiary {self.account_name} @ {self.bank_name}>"
