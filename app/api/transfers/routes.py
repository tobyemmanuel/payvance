"""
app/api/transfers/routes.py — Bank transfer endpoints.

Routes:
  POST /api/v1/transfers/              (initiate transfer)
  GET  /api/v1/transfers/banks         (list mock banks)
"""

from decimal import Decimal
from flask import Blueprint, request, current_app
from flask_jwt_extended import jwt_required, get_jwt_identity

from app import db, bcrypt
from app.models.account import Account
from app.models.transaction import Transaction
from app.models.beneficiary import Beneficiary
from app.models.admin_setting import AdminSetting
from app.schemas.transaction_schema import TransferSchema
from app.utils.responses import success, error
from app.utils.security import check_suspended, generate_reference, get_client_ip

transfers_bp    = Blueprint("transfers", __name__)
transfer_schema = TransferSchema()

# Mock list of Nigerian banks
MOCK_BANKS = [
    {"code": "044", "name": "Access Bank"},
    {"code": "014", "name": "Afribank"},
    {"code": "023", "name": "Citibank"},
    {"code": "050", "name": "Ecobank"},
    {"code": "011", "name": "First Bank"},
    {"code": "214", "name": "FCMB"},
    {"code": "070", "name": "Fidelity Bank"},
    {"code": "058", "name": "GTBank"},
    {"code": "301", "name": "Jaiz Bank"},
    {"code": "030", "name": "Heritage Bank"},
    {"code": "082", "name": "Keystone Bank"},
    {"code": "101", "name": "Providus Bank"},
    {"code": "076", "name": "Polaris Bank"},
    {"code": "039", "name": "Stanbic IBTC"},
    {"code": "232", "name": "Sterling Bank"},
    {"code": "032", "name": "Union Bank"},
    {"code": "033", "name": "UBA"},
    {"code": "215", "name": "Unity Bank"},
    {"code": "035", "name": "Wema Bank"},
    {"code": "057", "name": "Zenith Bank"},
    {"code": "999", "name": "Payvance Bank"},
]


def _get_fee():
    """Read transfer fee from admin settings, fall back to config."""
    s = AdminSetting.query.filter_by(key="transfer_fee").first()
    return Decimal(s.value) if s else Decimal(str(current_app.config["TRANSFER_FEE"]))


def _get_vat_rate():
    """Read VAT rate from admin settings, fall back to config."""
    s = AdminSetting.query.filter_by(key="vat_rate").first()
    return Decimal(s.value) if s else Decimal(str(current_app.config["VAT_RATE"]))


@transfers_bp.route("/banks", methods=["GET"])
@jwt_required()
def list_banks():
    """Return the list of supported banks (mock).
    ---
    tags: [Transfers]
    security: [{Bearer: []}]
    responses:
      200: {description: List of banks}
    """
    return success(MOCK_BANKS)


@transfers_bp.route("/", methods=["POST"])
@jwt_required()
@check_suspended
def initiate_transfer():
    """
    Initiate a bank transfer. Deducts amount + fee + VAT from source account.
    Requires a valid transaction PIN in the request body.
    ---
    tags: [Transfers]
    security: [{Bearer: []}]
    parameters:
      - in: body
        schema:
          required: [account_id, recipient_account, recipient_bank, amount, pin]
          properties:
            account_id:        {type: string}
            recipient_account: {type: string}
            recipient_bank:    {type: string}
            amount:            {type: number}
            narration:         {type: string}
            pin:               {type: string}
            save_beneficiary:  {type: boolean}
    responses:
      200: {description: Transfer successful}
      400: {description: Insufficient funds, bad PIN, or validation error}
    """
    user_id = get_jwt_identity()
    data    = request.get_json() or {}
    errors  = transfer_schema.validate(data)
    if errors:
        return error("Validation failed", 400, errors)

    # ── Verify PIN ────────────────────────────────
    from app.models.user import User
    user = User.query.get(user_id)
    if not user.transaction_pin_hash:
        return error("Transaction PIN not set. Set a PIN first.", 400)
    if not bcrypt.check_password_hash(user.transaction_pin_hash, data["pin"]):
        return error("Incorrect transaction PIN", 400)

    # ── Load and validate source account ─────────
    acct = Account.query.filter_by(id=data["account_id"], user_id=user_id).first()
    if not acct:
        return error("Source account not found", 404)
    if acct.is_frozen:
        return error("Account is frozen", 403)

    amount = Decimal(str(data["amount"]))
    if amount <= 0:
        return error("Amount must be positive", 400)

    # ── Compute charges ───────────────────────────
    fee      = _get_fee()
    vat_rate = _get_vat_rate()
    vat      = (fee * vat_rate).quantize(Decimal("0.01"))
    total    = amount + fee + vat

    if acct.balance < total:
        return error(f"Insufficient funds. Required: {total}, Available: {acct.balance}", 400)

    # ── Daily limit check ─────────────────────────
    from datetime import datetime, timedelta
    from sqlalchemy import func
    today_start = datetime.utcnow().replace(hour=0, minute=0, second=0, microsecond=0)
    daily_total = db.session.query(func.sum(Transaction.amount)).filter(
        Transaction.account_id == acct.id,
        Transaction.direction  == "debit",
        Transaction.type       == "transfer_debit",
        Transaction.status     == "success",
        Transaction.created_at >= today_start,
    ).scalar() or Decimal("0")

    max_daily = Decimal(str(current_app.config["MAX_TRANSFER_DAILY"]))
    if daily_total + amount > max_daily:
        return error(f"Daily transfer limit of {max_daily} reached", 400)

    # ── Execute transfer ──────────────────────────
    ref        = generate_reference("TRF")
    bal_before = acct.balance
    acct.balance         -= total
    acct.ledger_balance  -= total

    # Debit transaction
    debit_txn = Transaction(
        reference            = ref,
        account_id           = acct.id,
        type                 = "transfer_debit",
        amount               = amount,
        fee                  = fee,
        vat                  = vat,
        total                = total,
        currency             = acct.currency,
        direction            = "debit",
        balance_before       = bal_before,
        balance_after        = acct.balance,
        status               = "success",
        counterparty_account = data["recipient_account"],
        counterparty_bank    = data["recipient_bank"],
        description          = data.get("narration", "Bank Transfer"),
        narration            = data.get("narration", "Bank Transfer"),
        ip_address           = get_client_ip(),
    )
    db.session.add(debit_txn)

    # If recipient is also a Payvance account, credit internally
    recipient = Account.query.filter_by(account_number=data["recipient_account"]).first()
    if recipient:
        cr_before        = recipient.balance
        recipient.balance += amount
        recipient.ledger_balance += amount
        credit_txn = Transaction(
            reference            = generate_reference("TRF"),
            account_id           = recipient.id,
            type                 = "transfer_credit",
            amount               = amount,
            fee                  = Decimal("0"),
            vat                  = Decimal("0"),
            total                = amount,
            currency             = recipient.currency,
            direction            = "credit",
            balance_before       = cr_before,
            balance_after        = recipient.balance,
            status               = "success",
            counterparty_account = acct.account_number,
            counterparty_name    = acct.account_name,
            counterparty_bank    = "Payvance Bank",
            description          = data.get("narration", "Bank Transfer"),
        )
        db.session.add(credit_txn)

    # ── Optionally save beneficiary ───────────────
    if data.get("save_beneficiary"):
        existing = Beneficiary.query.filter_by(
            user_id=user_id,
            account_number=data["recipient_account"]
        ).first()
        if not existing:
            bene = Beneficiary(
                user_id        = user_id,
                account_number = data["recipient_account"],
                account_name   = recipient.account_name if recipient else data["recipient_account"],
                bank_name      = data["recipient_bank"],
            )
            db.session.add(bene)

    db.session.commit()

    # Fire async email alert
    try:
        from app.core.jobs.tasks import send_transaction_alert_task
        send_transaction_alert_task.delay(user_id, debit_txn.id)
    except Exception:
        pass

    return success({
        "reference":      ref,
        "amount":         str(amount),
        "fee":            str(fee),
        "vat":            str(vat),
        "total_deducted": str(total),
        "new_balance":    str(acct.balance),
    }, "Transfer successful")
