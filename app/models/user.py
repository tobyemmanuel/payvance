"""
app/models/user.py — User model with RBAC roles, 2FA, and status flags.
"""

import uuid
from datetime import datetime
from app import db


class User(db.Model):
    __tablename__ = "users"

    id         = db.Column(db.String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    email      = db.Column(db.String(255), unique=True, nullable=False, index=True)
    phone      = db.Column(db.String(20), unique=True, nullable=True)
    first_name = db.Column(db.String(100), nullable=False)
    last_name  = db.Column(db.String(100), nullable=False)
    password_hash = db.Column(db.String(255), nullable=False)
    role       = db.Column(db.String(20), nullable=False, default="user")  # "user" | "admin"

    # Status flags
    is_active      = db.Column(db.Boolean, default=True)
    is_verified    = db.Column(db.Boolean, default=False)
    is_suspended   = db.Column(db.Boolean, default=False)
    suspension_reason = db.Column(db.Text, nullable=True)

    # Profile
    avatar_url     = db.Column(db.String(500), nullable=True)
    date_of_birth  = db.Column(db.Date, nullable=True)
    address        = db.Column(db.Text, nullable=True)
    bvn            = db.Column(db.String(20), nullable=True)  # mocked

    # 2FA
    totp_secret    = db.Column(db.String(64), nullable=True)
    is_2fa_enabled = db.Column(db.Boolean, default=False)

    # Transaction PIN (hashed)
    transaction_pin_hash = db.Column(db.String(255), nullable=True)

    # Tokens
    email_verification_token = db.Column(db.String(255), nullable=True)
    password_reset_token     = db.Column(db.String(255), nullable=True)
    password_reset_expires   = db.Column(db.DateTime, nullable=True)

    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    last_login = db.Column(db.DateTime, nullable=True)

    # ── Relationships ─────────────────────────────
    accounts     = db.relationship("Account", back_populates="user", cascade="all, delete-orphan")
    beneficiaries = db.relationship("Beneficiary", back_populates="user", cascade="all, delete-orphan")
    cards        = db.relationship("Card", back_populates="user", cascade="all, delete-orphan")
    loans        = db.relationship("Loan", back_populates="user", cascade="all, delete-orphan")
    blog_posts   = db.relationship("BlogPost", back_populates="author", cascade="all, delete-orphan")

    def __repr__(self):
        return f"<User {self.email} [{self.role}]>"

    @property
    def full_name(self):
        return f"{self.first_name} {self.last_name}"

    def is_admin(self):
        return self.role == "admin"
