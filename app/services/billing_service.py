"""
app/services/billing_service.py — Reusable billing logic for recurring bill execution.
"""

from decimal import Decimal
from app import db
from app.models.account import Account
from app.models.bill import BillPayment
from app.models.transaction import Transaction
from app.utils.security import generate_reference
import secrets


def execute_bill_payment(recurring_bill):
    """
    Execute a single recurring bill payment.
    Raises ValueError if funds are insufficient or account is inactive.
    """
    acct = Account.query.get(recurring_bill.account_id)
    if not acct or not acct.is_active or acct.is_frozen:
        raise ValueError("Account unavailable for recurring payment")

    amount = recurring_bill.amount
    fee    = Decimal("100.00")
    total  = amount + fee

    if acct.balance < total:
        raise ValueError(f"Insufficient funds for recurring bill {recurring_bill.id}")

    ref        = generate_reference("RBILL")
    bal_before = acct.balance
    acct.balance        -= total
    acct.ledger_balance -= total

    mock_token = secrets.token_hex(10).upper() if recurring_bill.category == "electricity" else None

    bill = BillPayment(
        user_id     = recurring_bill.user_id,
        account_id  = acct.id,
        reference   = ref,
        biller_name = recurring_bill.biller_name,
        biller_code = recurring_bill.biller_code,
        category    = recurring_bill.category,
        customer_id = recurring_bill.customer_id,
        amount      = amount,
        fee         = fee,
        status      = "success",
        token       = mock_token,
    )
    txn = Transaction(
        reference    = ref,
        account_id   = acct.id,
        type         = f"bill_{recurring_bill.category}",
        amount       = amount,
        fee          = fee,
        vat          = Decimal("0"),
        total        = total,
        direction    = "debit",
        balance_before= bal_before,
        balance_after= acct.balance,
        status       = "success",
        description  = f"Recurring: {recurring_bill.biller_name} — {recurring_bill.customer_id}",
    )
    db.session.add(bill)
    db.session.add(txn)
    # Caller is responsible for commit
