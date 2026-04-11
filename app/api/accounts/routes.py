"""
app/api/accounts/routes.py — Account & balance management.

Routes:
  GET  /api/v1/accounts/<id>
  GET  /api/v1/accounts/lookup?account_number=&bank=
  GET  /api/v1/accounts/<id>/balance
  POST /api/v1/accounts
  GET  /api/v1/accounts/<id>/statement  (CSV download)
"""

import csv
import io
from flask import Blueprint, request, make_response
from flask_jwt_extended import jwt_required, get_jwt_identity

from app import db
from app.models.account import Account
from app.models.transaction import Transaction
from app.schemas.transaction_schema import AccountSchema, TransactionSchema
from app.utils.responses import success, error
from app.utils.security import check_suspended
from app.core.cache.service import get_cached, set_cached

accounts_bp    = Blueprint("accounts", __name__)
account_schema = AccountSchema()
txn_schema     = TransactionSchema(many=True)


def _owned_account(account_id, user_id):
    """Return account if it belongs to the user, else None."""
    return Account.query.filter_by(id=account_id, user_id=user_id).first()


@accounts_bp.route("/<string:account_id>", methods=["GET"])
@jwt_required()
def get_account(account_id):
    """Get account details by ID.
    ---
    tags: [Accounts]
    security: [{Bearer: []}]
    responses:
      200: {description: Account detail}
    """
    acct = _owned_account(account_id, get_jwt_identity())
    if not acct:
        return error("Account not found", 404)

    cache_key = f"account:{account_id}"
    cached    = get_cached(cache_key)
    if cached:
        return success(cached)

    data = account_schema.dump(acct)
    set_cached(cache_key, data, timeout=60)
    return success(data)


@accounts_bp.route("/<string:account_id>/balance", methods=["GET"])
@jwt_required()
def get_balance(account_id):
    """Get live balance for an account.
    ---
    tags: [Accounts]
    security: [{Bearer: []}]
    responses:
      200: {description: Current balance}
    """
    acct = _owned_account(account_id, get_jwt_identity())
    if not acct:
        return error("Account not found", 404)
    return success({
        "account_number": acct.account_number,
        "currency":       acct.currency,
        "balance":        str(acct.balance),
        "ledger_balance": str(acct.ledger_balance),
    })


@accounts_bp.route("/lookup", methods=["GET"])
@jwt_required()
def lookup_account():
    """
    Look up an account number to get the account name.
    Demonstrates query string parameters.
    ---
    tags: [Accounts]
    security: [{Bearer: []}]
    parameters:
      - {in: query, name: account_number, type: string, required: true}
      - {in: query, name: bank, type: string}
    responses:
      200: {description: Account name}
      404: {description: Account not found}
    """
    acct_no = request.args.get("account_number", "").strip()
    # bank param is accepted for UX but we mock a single bank
    if not acct_no:
        return error("account_number query param is required", 400)

    cache_key = f"lookup:{acct_no}"
    cached    = get_cached(cache_key)
    if cached:
        return success(cached)

    acct = Account.query.filter_by(account_number=acct_no, is_active=True).first()
    if not acct:
        return error("Account not found", 404)

    data = {
        "account_number": acct.account_number,
        "account_name":   acct.account_name,
        "bank":           "Payvance Bank",
    }
    set_cached(cache_key, data, timeout=120)
    return success(data)


@accounts_bp.route("", methods=["POST"])
@jwt_required()
@check_suspended
def create_account():
    """Open a new bank account for the authenticated user.
    ---
    tags: [Accounts]
    security: [{Bearer: []}]
    parameters:
      - in: body
        schema:
          properties:
            account_type: {type: string, enum: [savings, current]}
    responses:
      201: {description: Account created}
    """
    user_id      = get_jwt_identity()
    data         = request.get_json() or {}
    account_type = data.get("account_type", "savings")

    if account_type not in ("savings", "current"):
        return error("account_type must be 'savings' or 'current'", 400)

    from app.models.user import User
    user = User.query.get(user_id)
    acct = Account(
        user_id      = user_id,
        account_name = user.full_name,
        account_type = account_type,
    )
    db.session.add(acct)
    db.session.commit()
    return success(account_schema.dump(acct), "Account created", 201)


@accounts_bp.route("/<string:account_id>/statement", methods=["GET"])
@jwt_required()
def download_statement(account_id):
    """
    Download a CSV account statement.
    Demonstrates file / stream response and query param date filters.
    ---
    tags: [Accounts]
    security: [{Bearer: []}]
    parameters:
      - {in: query, name: from_date, type: string, format: date}
      - {in: query, name: to_date,   type: string, format: date}
    produces: [text/csv]
    responses:
      200: {description: CSV file download}
    """
    from datetime import datetime as dt
    acct = _owned_account(account_id, get_jwt_identity())
    if not acct:
        return error("Account not found", 404)

    q = Transaction.query.filter_by(account_id=account_id)

    from_date = request.args.get("from_date")
    to_date   = request.args.get("to_date")
    if from_date:
        q = q.filter(Transaction.created_at >= dt.fromisoformat(from_date))
    if to_date:
        q = q.filter(Transaction.created_at <= dt.fromisoformat(to_date))

    txns = q.order_by(Transaction.created_at.desc()).all()

    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(["Date", "Reference", "Type", "Direction", "Amount", "Fee", "VAT", "Total", "Balance After", "Status", "Description"])
    for t in txns:
        writer.writerow([
            t.created_at.strftime("%Y-%m-%d %H:%M"),
            t.reference, t.type, t.direction,
            t.amount, t.fee, t.vat, t.total,
            t.balance_after, t.status, t.description or "",
        ])

    response = make_response(output.getvalue())
    response.headers["Content-Type"]        = "text/csv"
    response.headers["Content-Disposition"] = f"attachment; filename=statement_{acct.account_number}.csv"
    return response
