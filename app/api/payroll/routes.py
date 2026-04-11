"""
app/api/payroll/routes.py — Payroll batch disbursement.
"""

from decimal import Decimal
from flask import Blueprint, request
from flask_jwt_extended import jwt_required, get_jwt_identity

from app import db, bcrypt
from app.models.payroll import PayrollBatch, PayrollItem
from app.models.account import Account
from app.models.transaction import Transaction
from app.utils.responses import success, error
from app.utils.security import check_suspended, generate_reference
from app.utils.pagination import paginate

payroll_bp = Blueprint("payroll", __name__)


@payroll_bp.route("/", methods=["POST"])
@jwt_required()
@check_suspended
def create_payroll():
    """Create and process a payroll batch.
    ---
    tags: [Payroll]
    security: [{Bearer: []}]
    parameters:
      - in: body
        schema:
          required: [account_id, name, employees, pin]
          properties:
            account_id: {type: string}
            name:       {type: string}
            pin:        {type: string}
            employees:
              type: array
              items:
                properties:
                  employee_name:  {type: string}
                  account_number: {type: string}
                  bank_name:      {type: string}
                  amount:         {type: number}
    responses:
      201: {description: Payroll batch processed}
    """
    from app.models.user import User
    user_id  = get_jwt_identity()
    data     = request.get_json() or {}
    user     = User.query.get(user_id)

    if not user.transaction_pin_hash or not bcrypt.check_password_hash(user.transaction_pin_hash, data.get("pin", "")):
        return error("Incorrect transaction PIN", 400)

    acct = Account.query.filter_by(id=data.get("account_id"), user_id=user_id).first()
    if not acct:
        return error("Account not found", 404)

    employees    = data.get("employees", [])
    if not employees:
        return error("Employee list cannot be empty", 400)

    total_amount = sum(Decimal(str(e["amount"])) for e in employees)
    fee_per      = Decimal("50")
    total_fee    = fee_per * len(employees)
    grand_total  = total_amount + total_fee

    if acct.balance < grand_total:
        return error(f"Insufficient funds. Required: {grand_total}", 400)

    # Create batch
    batch = PayrollBatch(
        user_id      = user_id,
        account_id   = acct.id,
        name         = data.get("name", "Payroll"),
        total_amount = total_amount,
        total_fee    = total_fee,
        status       = "processing",
    )
    db.session.add(batch)
    db.session.flush()

    bal_before          = acct.balance
    acct.balance       -= grand_total
    acct.ledger_balance -= grand_total

    for emp in employees:
        item = PayrollItem(
            batch_id       = batch.id,
            employee_name  = emp["employee_name"],
            account_number = emp["account_number"],
            bank_name      = emp["bank_name"],
            amount         = Decimal(str(emp["amount"])),
            status         = "success",
            transaction_ref= generate_reference("PAY"),
        )
        db.session.add(item)

    # Master debit transaction
    txn = Transaction(
        reference    = generate_reference("PAYROLL"),
        account_id   = acct.id,
        type         = "payroll",
        amount       = total_amount,
        fee          = total_fee,
        vat          = Decimal("0"),
        total        = grand_total,
        direction    = "debit",
        balance_before= bal_before,
        balance_after= acct.balance,
        status       = "success",
        description  = f"Payroll: {batch.name}",
    )
    db.session.add(txn)

    batch.status = "completed"
    from datetime import datetime
    batch.processed_at = datetime.utcnow()
    db.session.commit()

    return success({
        "batch_id":     batch.id,
        "employees":    len(employees),
        "total_amount": str(total_amount),
        "total_fee":    str(total_fee),
        "new_balance":  str(acct.balance),
    }, "Payroll processed successfully", 201)


@payroll_bp.route("/", methods=["GET"])
@jwt_required()
def list_payrolls():
    """List payroll batches for the authenticated user.
    ---
    tags: [Payroll]
    security: [{Bearer: []}]
    responses:
      200: {description: Payroll batches}
    """
    user_id = get_jwt_identity()
    q       = PayrollBatch.query.filter_by(user_id=user_id).order_by(PayrollBatch.created_at.desc())
    items, total, page, page_size = paginate(q)
    data = [{
        "id": b.id, "name": b.name, "status": b.status,
        "total_amount": str(b.total_amount), "total_fee": str(b.total_fee),
        "processed_at": b.processed_at.isoformat() if b.processed_at else None,
        "created_at": b.created_at.isoformat(),
    } for b in items]
    from app.utils.responses import paginated
    return paginated(data, total, page, page_size)
