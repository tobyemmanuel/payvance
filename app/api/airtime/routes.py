"""
app/api/airtime/routes.py — Airtime purchase endpoint.
"""

from decimal import Decimal
from flask import Blueprint, request, current_app
from flask_jwt_extended import jwt_required, get_jwt_identity

from app import db, bcrypt
from app.models.account import Account
from app.models.transaction import Transaction
from app.models.admin_setting import AdminSetting
from app.schemas.transaction_schema import AirtimeSchema
from app.utils.responses import success, error
from app.utils.security import check_suspended, generate_reference, get_client_ip

airtime_bp     = Blueprint("airtime", __name__)
airtime_schema = AirtimeSchema()


@airtime_bp.route("/", methods=["POST"])
@jwt_required()
@check_suspended
def buy_airtime():
    """
    Purchase airtime for any network.
    ---
    tags: [Airtime]
    security: [{Bearer: []}]
    parameters:
      - in: body
        schema:
          required: [account_id, phone, network, amount, pin]
          properties:
            account_id: {type: string}
            phone:      {type: string}
            network:    {type: string, enum: [MTN, Airtel, Glo, 9mobile]}
            amount:     {type: number}
            pin:        {type: string}
    responses:
      200: {description: Airtime purchased}
    """
    user_id = get_jwt_identity()
    data    = request.get_json() or {}
    errors  = airtime_schema.validate(data)
    if errors:
        return error("Validation failed", 400, errors)

    from app.models.user import User
    user = User.query.get(user_id)
    if not user.transaction_pin_hash or not bcrypt.check_password_hash(user.transaction_pin_hash, data["pin"]):
        return error("Incorrect transaction PIN", 400)

    acct = Account.query.filter_by(id=data["account_id"], user_id=user_id).first()
    if not acct:
        return error("Account not found", 404)

    amount = Decimal(str(data["amount"]))
    # Small convenience fee (e.g. 1%)
    s      = AdminSetting.query.filter_by(key="airtime_fee_percent").first()
    fee_pct = Decimal(s.value) if s else Decimal(str(current_app.config["AIRTIME_FEE_PERCENT"]))
    fee    = (amount * fee_pct).quantize(Decimal("0.01"))
    total  = amount + fee

    if acct.balance < total:
        return error("Insufficient funds", 400)

    ref        = generate_reference("AIR")
    bal_before = acct.balance
    acct.balance        -= total
    acct.ledger_balance -= total

    txn = Transaction(
        reference    = ref,
        account_id   = acct.id,
        type         = "airtime",
        amount       = amount,
        fee          = fee,
        vat          = Decimal("0"),
        total        = total,
        direction    = "debit",
        balance_before= bal_before,
        balance_after= acct.balance,
        status       = "success",
        description  = f"{data['network']} airtime — {data['phone']}",
        metadata     = {"network": data["network"], "phone": data["phone"]},
        ip_address   = get_client_ip(),
    )
    db.session.add(txn)
    db.session.commit()

    return success({"reference": ref, "amount": str(amount), "new_balance": str(acct.balance)}, "Airtime purchased")
