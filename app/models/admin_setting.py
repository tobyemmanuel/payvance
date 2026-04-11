"""
app/models/admin_setting.py — Key-value store for admin-configurable settings.
Covers VAT rate, fees, transfer charges, etc.
"""

import uuid
from datetime import datetime
from app import db


class AdminSetting(db.Model):
    __tablename__ = "admin_settings"

    id    = db.Column(db.String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    key   = db.Column(db.String(100), unique=True, nullable=False, index=True)
    value = db.Column(db.Text, nullable=False)
    label = db.Column(db.String(255), nullable=True)   # human-readable name
    group = db.Column(db.String(100), nullable=True)   # fees | limits | tax | general

    updated_by = db.Column(db.String(36), db.ForeignKey("users.id"), nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    def __repr__(self):
        return f"<AdminSetting {self.key}={self.value}>"
