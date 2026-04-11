"""
app/models/__init__.py — Import all models so Alembic / Flask-Migrate can detect them.
"""

from app.models.user import User
from app.models.account import Account
from app.models.transaction import Transaction
from app.models.beneficiary import Beneficiary
from app.models.card import Card
from app.models.loan import Loan
from app.models.bill import BillPayment, RecurringBill
from app.models.payroll import PayrollBatch, PayrollItem
from app.models.admin_setting import AdminSetting
from app.models.blog_post import BlogPost

__all__ = [
    "User", "Account", "Transaction", "Beneficiary",
    "Card", "Loan", "BillPayment", "RecurringBill",
    "PayrollBatch", "PayrollItem", "AdminSetting", "BlogPost",
]
