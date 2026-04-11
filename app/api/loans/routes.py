"""
app/api/loans/routes.py — Loan application and repayment.
"""

from decimal import Decimal
from flask import Blueprint, request
from flask_jwt_extended import jwt_required, get_jwt_identity

from app import db, bcrypt
from app.models.loan import Loan
from app.models.account import Account
from app.models.transaction import Transaction
from app.schemas.transaction_schema import LoanApplicationSchema
from app.utils.responses import success, error
from app.utils.security import check_suspended, generate_reference
from app.utils.pagination import paginate

loans_bp    = Blueprint("loans", __name__)
loan_schema = LoanApplicationSchema()


@loans_bp.route("/", methods=["POST"])
@jwt_required()
@check_suspended
def apply_loan():
    """Apply for a loan.
    ---
    tags: [Loans]
    security: [{Bearer: []}]
    parameters:
      - in: body
        schema:
          required: [account_id, amount_requested, tenure_months]
          properties:
            account_id:       {type: string}
            amount_requested: {type: number}
            tenure_months:    {type: integer}
            purpose:          {type: string}
    responses:
      201: {description: Loan application submitted}
    """
    user_id = get_jwt_identity()
    data    = request.get_json() or {}
    errors  = loan_schema.validate(data)
    if errors:
        return error("Validation failed", 400, errors)

    acct = Account.query.filter_by(id=data["account_id"], user_id=user_id).first()
    if not acct:
        return error("Account not found", 404)

    # One active loan at a time rule
    active = Loan.query.filter(
        Loan.user_id == user_id,
        Loan.status.in_(["pending", "approved", "disbursed"]),
    ).first()
    if active:
        return error("You already have an active loan application", 400)

    loan = Loan(
        user_id          = user_id,
        account_id       = acct.id,
        amount_requested = Decimal(str(data["amount_requested"])),
        tenure_months    = data["tenure_months"],
        purpose          = data.get("purpose", ""),
    )
    db.session.add(loan)
    db.session.commit()
    return success({"loan_id": loan.id, "status": loan.status}, "Loan application submitted. Awaiting review.", 201)


@loans_bp.route("/", methods=["GET"])
@jwt_required()
def list_loans():
    """List all loan applications for the authenticated user.
    ---
    tags: [Loans]
    security: [{Bearer: []}]
    responses:
      200: {description: Loans list}
    """
    user_id = get_jwt_identity()
    q       = Loan.query.filter_by(user_id=user_id).order_by(Loan.created_at.desc())
    items, total, page, page_size = paginate(q)
    data = [{
        "id": l.id, "status": l.status,
        "amount_requested": str(l.amount_requested),
        "amount_approved":  str(l.amount_approved) if l.amount_approved else None,
        "outstanding":      str(l.outstanding) if l.outstanding else None,
        "tenure_months": l.tenure_months,
        "interest_rate": str(l.interest_rate),
        "due_date": l.due_date.isoformat() if l.due_date else None,
        "created_at": l.created_at.isoformat(),
    } for l in items]
    from app.utils.responses import paginated
    return paginated(data, total, page, page_size)


@loans_bp.route("/<string:loan_id>/repay", methods=["POST"])
@jwt_required()
@check_suspended
def repay_loan(loan_id):
    """Make a repayment toward an active loan.
    ---
    tags: [Loans]
    security: [{Bearer: []}]
    parameters:
      - in: body
        schema:
          required: [account_id, amount, pin]
          properties:
            account_id: {type: string}
            amount:     {type: number}
            pin:        {type: string}
    responses:
      200: {description: Repayment successful}
    """
    from app.models.user import User
    user_id = get_jwt_identity()
    data    = request.get_json() or {}
    loan    = Loan.query.filter_by(id=loan_id, user_id=user_id).first()
    if not loan or loan.status not in ("disbursed",):
        return error("Active loan not found", 404)

    user = User.query.get(user_id)
    if not user.transaction_pin_hash or not bcrypt.check_password_hash(user.transaction_pin_hash, data.get("pin", "")):
        return error("Incorrect transaction PIN", 400)

    acct   = Account.query.filter_by(id=data.get("account_id"), user_id=user_id).first()
    amount = Decimal(str(data.get("amount", 0)))
    if not acct or amount <= 0:
        return error("Invalid account or amount", 400)
    if acct.balance < amount:
        return error("Insufficient funds", 400)

    repay_amount    = min(amount, loan.outstanding)
    acct.balance   -= repay_amount
    acct.ledger_balance -= repay_amount
    loan.amount_repaid  += repay_amount
    loan.outstanding    -= repay_amount

    if loan.outstanding <= 0:
        loan.status     = "repaid"
        loan.outstanding = Decimal("0")

    ref = generate_reference("REPAY")
    txn = Transaction(
        reference    = ref,
        account_id   = acct.id,
        type         = "loan_repayment",
        amount       = repay_amount,
        fee          = Decimal("0"),
        vat          = Decimal("0"),
        total        = repay_amount,
        direction    = "debit",
        balance_before= acct.balance + repay_amount,
        balance_after= acct.balance,
        status       = "success",
        description  = f"Loan repayment — {loan.id}",
    )
    db.session.add(txn)
    db.session.commit()
    return success({
        "reference":   ref,
        "repaid":      str(repay_amount),
        "outstanding": str(loan.outstanding),
        "loan_status": loan.status,
    }, "Repayment successful")
