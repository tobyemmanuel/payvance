"""
app/models/card.py — Virtual/physical card model (mocked).
"""

import uuid
import random
from datetime import datetime, date
from app import db


def mock_card_number():
    """Generate a mock masked card number."""
    return f"4{''.join([str(random.randint(0,9)) for _ in range(11)])}****"


class Card(db.Model):
    __tablename__ = "cards"

    id          = db.Column(db.String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    user_id     = db.Column(db.String(36), db.ForeignKey("users.id"), nullable=False)
    account_id  = db.Column(db.String(36), db.ForeignKey("accounts.id"), nullable=False)

    card_number_masked = db.Column(db.String(20), nullable=False, default=mock_card_number)
    card_type   = db.Column(db.String(20), default="virtual")   # virtual | physical
    brand       = db.Column(db.String(20), default="visa")      # visa | mastercard
    cvv_hash    = db.Column(db.String(255), nullable=True)      # hashed for security
    expiry_date = db.Column(db.Date, nullable=False)
    billing_address = db.Column(db.Text, nullable=True)

    status      = db.Column(db.String(20), default="active")   # active | frozen | terminated
    daily_limit = db.Column(db.Numeric(18, 2), default=500_000.00)

    created_at  = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at  = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    user    = db.relationship("User", back_populates="cards")
    account = db.relationship("Account")

    def __repr__(self):
        return f"<Card {self.card_number_masked} [{self.status}]>"
