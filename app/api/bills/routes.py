"""
app/api/bills/routes.py — Bill payment and recurring bills.

Routes:
  POST /api/v1/bills/pay
  GET  /api/v1/bills/history
  POST /api/v1/bills/recurring
  GET  /api/v1/bills/recurring
  PUT  /api/v1/bills/recurring/<id>
  DELETE /api/v1/bills/recurring/<id>
"""

from decimal import Decimal
from datetime import datetime, timedelta
from flask import Blueprint, request, current_app
from flask_jwt_extended import jwt_required, get_jwt_identity

from app import db, bcrypt
from app.models.account import Account
from app.models.transaction import Transaction
from app.models.bill import BillPayment, RecurringBill
from app.schemas.transaction_schema import BillPaymentSchema
from app.utils.responses import success, error
from app.utils.security import check_suspended, generate_reference, get_client_ip
from app.utils.pagination import paginate

bills_bp    = Blueprint("bills", __name__)
bill_schema = BillPaymentSchema()


def _charge_bill(acct, amount, biller_name, category, customer_id, biller_code=None):
    """Core billing logic — deduct funds and create records."""
    fee   = Decimal("100.00")  # flat bill fee
    total = amount + fee

    if acct.balance < total:
        raise ValueError("Insufficient funds")

    ref        = generate_reference("BILL")
    bal_before = acct.balance
    acct.balance        -= total
    acct.ledger_balance -= total

    import secrets
    mock_token = secrets.token_hex(10).upper() if category == "electricity" else None

    bill = BillPayment(
        user_id     = acct.user_id,
        account_id  = acct.id,
        reference   = ref,
        biller_name = biller_name,
        biller_code = biller_code,
        category    = category,
        customer_id = customer_id,
        amount      = amount,
        fee         = fee,
        status      = "success",
        token       = mock_token,
    )
    txn = Transaction(
        reference    = ref,
        account_id   = acct.id,
        type         = f"bill_{category}",
        amount       = amount,
        fee          = fee,
        vat          = Decimal("0"),
        total        = total,
        direction    = "debit",
        balance_before= bal_before,
        balance_after= acct.balance,
        status       = "success",
        description  = f"{biller_name} — {customer_id}",
        ip_address   = get_client_ip(),
    )
    db.session.add(bill)
    db.session.add(txn)
    return bill, ref


@bills_bp.route("/pay", methods=["POST"])
@jwt_required()
@check_suspended
def pay_bill():
    """Pay a utility bill (electricity, TV, internet, water).
    ---
    tags: [Bills]
    security: [{Bearer: []}]
    parameters:
      - in: body
        schema:
          required: [account_id, biller_name, category, customer_id, amount, pin]
    responses:
      200: {description: Bill paid}
    """
    user_id = get_jwt_identity()
    data    = request.get_json() or {}
    errors  = bill_schema.validate(data)
    if errors:
        return error("Validation failed", 400, errors)

    from app.models.user import User
    user = User.query.get(user_id)
    if not user.transaction_pin_hash or not bcrypt.check_password_hash(user.transaction_pin_hash, data["pin"]):
        return error("Incorrect transaction PIN", 400)

    acct = Account.query.filter_by(id=data["account_id"], user_id=user_id).first()
    if not acct:
        return error("Account not found", 404)

    try:
        bill, ref = _charge_bill(
            acct, Decimal(str(data["amount"])),
            data["biller_name"], data["category"],
            data["customer_id"], data.get("biller_code"),
        )
        db.session.commit()
        resp = {"reference": ref, "new_balance": str(acct.balance)}
        if bill.token:
            resp["electricity_token"] = bill.token
        return success(resp, "Bill payment successful")
    except ValueError as e:
        return error(str(e), 400)


@bills_bp.route("/history", methods=["GET"])
@jwt_required()
def bill_history():
    """Get bill payment history.
    ---
    tags: [Bills]
    security: [{Bearer: []}]
    responses:
      200: {description: Paginated bill history}
    """
    user_id  = get_jwt_identity()
    q        = BillPayment.query.filter_by(user_id=user_id).order_by(BillPayment.created_at.desc())
    items, total, page, page_size = paginate(q)
    data = [{
        "id": b.id, "reference": b.reference, "biller_name": b.biller_name,
        "category": b.category, "amount": str(b.amount), "status": b.status,
        "token": b.token, "created_at": b.created_at.isoformat(),
    } for b in items]
    from app.utils.responses import paginated
    return paginated(data, total, page, page_size)


@bills_bp.route("/recurring", methods=["POST"])
@jwt_required()
@check_suspended
def create_recurring():
    """Set up a recurring bill payment.
    ---
    tags: [Bills]
    security: [{Bearer: []}]
    parameters:
      - in: body
        schema:
          required: [account_id, biller_name, category, customer_id, amount, frequency]
          properties:
            frequency: {type: string, enum: [daily, weekly, monthly]}
    responses:
      201: {description: Recurring bill created}
    """
    user_id = get_jwt_identity()
    data    = request.get_json() or {}

    acct = Account.query.filter_by(id=data.get("account_id"), user_id=user_id).first()
    if not acct:
        return error("Account not found", 404)

    frequency = data.get("frequency", "monthly")
    if frequency not in ("daily", "weekly", "monthly"):
        return error("frequency must be daily, weekly, or monthly", 400)

    next_run = datetime.utcnow() + timedelta(days={"daily": 1, "weekly": 7, "monthly": 30}[frequency])
    rb = RecurringBill(
        user_id     = user_id,
        account_id  = acct.id,
        biller_name = data["biller_name"],
        biller_code = data.get("biller_code"),
        category    = data["category"],
        customer_id = data["customer_id"],
        amount      = Decimal(str(data["amount"])),
        frequency   = frequency,
        next_run_at = next_run,
    )
    db.session.add(rb)
    db.session.commit()
    return success({"id": rb.id, "next_run_at": rb.next_run_at.isoformat()}, "Recurring bill created", 201)


@bills_bp.route("/recurring", methods=["GET"])
@jwt_required()
def list_recurring():
    """List all recurring bills for the user.
    ---
    tags: [Bills]
    security: [{Bearer: []}]
    responses:
      200: {description: Recurring bills}
    """
    user_id = get_jwt_identity()
    bills   = RecurringBill.query.filter_by(user_id=user_id).all()
    data    = [{
        "id": b.id, "biller_name": b.biller_name, "category": b.category,
        "amount": str(b.amount), "frequency": b.frequency,
        "next_run_at": b.next_run_at.isoformat(), "is_active": b.is_active,
    } for b in bills]
    return success(data)


@bills_bp.route("/recurring/<string:bill_id>", methods=["PUT"])
@jwt_required()
def toggle_recurring(bill_id):
    """Activate or deactivate a recurring bill.
    ---
    tags: [Bills]
    security: [{Bearer: []}]
    parameters:
      - in: body
        schema:
          properties:
            is_active: {type: boolean}
    responses:
      200: {description: Recurring bill updated}
    """
    user_id = get_jwt_identity()
    rb      = RecurringBill.query.filter_by(id=bill_id, user_id=user_id).first()
    if not rb:
        return error("Recurring bill not found", 404)
    data       = request.get_json() or {}
    rb.is_active = data.get("is_active", rb.is_active)
    db.session.commit()
    return success({"is_active": rb.is_active}, "Updated")


@bills_bp.route("/recurring/<string:bill_id>", methods=["DELETE"])
@jwt_required()
def delete_recurring(bill_id):
    """Delete a recurring bill.
    ---
    tags: [Bills]
    security: [{Bearer: []}]
    responses:
      200: {description: Deleted}
    """
    user_id = get_jwt_identity()
    rb      = RecurringBill.query.filter_by(id=bill_id, user_id=user_id).first()
    if not rb:
        return error("Recurring bill not found", 404)
    db.session.delete(rb)
    db.session.commit()
    return success(message="Recurring bill deleted")
