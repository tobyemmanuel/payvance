"""
app/api/transactions/routes.py — Transaction history and AI analysis.

Routes:
  GET  /api/v1/transactions/                   (paginated history)
  GET  /api/v1/transactions/<id>               (single detail)
  GET  /api/v1/transactions/<id>/receipt       (PDF receipt)
  POST /api/v1/transactions/analyse            (AI spend analysis)
"""

import io
from decimal import Decimal
from flask import Blueprint, request, make_response
from flask_jwt_extended import jwt_required, get_jwt_identity

from app import db
from app.models.account import Account
from app.models.transaction import Transaction
from app.schemas.transaction_schema import TransactionSchema
from app.utils.responses import success, error, paginated
from app.utils.pagination import paginate
from app.services.ai.groq_service import analyse_transactions

transactions_bp = Blueprint("transactions", __name__)
txn_schema      = TransactionSchema()
txns_schema     = TransactionSchema(many=True)


def _user_account_ids(user_id):
    """Return list of account IDs belonging to the user."""
    return [a.id for a in Account.query.filter_by(user_id=user_id).all()]


@transactions_bp.route("/", methods=["GET"])
@jwt_required()
def list_transactions():
    """
    List transactions for the authenticated user.
    Supports filtering via query strings.
    ---
    tags: [Transactions]
    security: [{Bearer: []}]
    parameters:
      - {in: query, name: account_id, type: string}
      - {in: query, name: type,       type: string}
      - {in: query, name: direction,  type: string, enum: [debit, credit]}
      - {in: query, name: status,     type: string}
      - {in: query, name: from_date,  type: string, format: date}
      - {in: query, name: to_date,    type: string, format: date}
      - {in: query, name: page,       type: integer}
      - {in: query, name: page_size,  type: integer}
    responses:
      200: {description: Paginated transactions}
    """
    from datetime import datetime as dt
    user_id     = get_jwt_identity()
    account_ids = _user_account_ids(user_id)
    q           = Transaction.query.filter(Transaction.account_id.in_(account_ids))

    # Optional filters
    account_id = request.args.get("account_id")
    txn_type   = request.args.get("type")
    direction  = request.args.get("direction")
    status     = request.args.get("status")
    from_date  = request.args.get("from_date")
    to_date    = request.args.get("to_date")

    if account_id and account_id in account_ids:
        q = q.filter(Transaction.account_id == account_id)
    if txn_type:   q = q.filter(Transaction.type == txn_type)
    if direction:  q = q.filter(Transaction.direction == direction)
    if status:     q = q.filter(Transaction.status == status)
    if from_date:
        q = q.filter(Transaction.created_at >= dt.fromisoformat(from_date))
    if to_date:
        q = q.filter(Transaction.created_at <= dt.fromisoformat(to_date))

    q = q.order_by(Transaction.created_at.desc())
    items, total, page, page_size = paginate(q)
    return paginated(txns_schema.dump(items), total, page, page_size)


@transactions_bp.route("/<string:txn_id>", methods=["GET"])
@jwt_required()
def get_transaction(txn_id):
    """Get a single transaction detail.
    ---
    tags: [Transactions]
    security: [{Bearer: []}]
    parameters:
      - {in: path, name: txn_id, type: string}
    responses:
      200: {description: Transaction detail}
      404: {description: Not found}
    """
    user_id     = get_jwt_identity()
    account_ids = _user_account_ids(user_id)
    txn         = Transaction.query.filter(
        Transaction.id == txn_id,
        Transaction.account_id.in_(account_ids),
    ).first()

    if not txn:
        return error("Transaction not found", 404)
    return success(txn_schema.dump(txn))


@transactions_bp.route("/<string:txn_id>/receipt", methods=["GET"])
@jwt_required()
def download_receipt(txn_id):
    """
    Download a PDF receipt for a transaction.
    Demonstrates PDF generation and file streaming.
    ---
    tags: [Transactions]
    security: [{Bearer: []}]
    produces: [application/pdf]
    responses:
      200: {description: PDF receipt}
    """
    from reportlab.lib.pagesizes import A4
    from reportlab.pdfgen import canvas

    user_id     = get_jwt_identity()
    account_ids = _user_account_ids(user_id)
    txn         = Transaction.query.filter(
        Transaction.id == txn_id,
        Transaction.account_id.in_(account_ids),
    ).first()

    if not txn:
        return error("Transaction not found", 404)

    buf = io.BytesIO()
    c   = canvas.Canvas(buf, pagesize=A4)
    w, h = A4

    # Header
    c.setFont("Helvetica-Bold", 20)
    c.drawString(50, h - 60, "Payvance")
    c.setFont("Helvetica", 11)
    c.drawString(50, h - 80, "Transaction Receipt")

    # Divider
    c.line(50, h - 90, w - 50, h - 90)

    # Fields
    fields = [
        ("Reference",    txn.reference),
        ("Type",         txn.type.replace("_", " ").title()),
        ("Direction",    txn.direction.title()),
        ("Amount",       f"{txn.currency} {txn.amount:,.2f}"),
        ("Fee",          f"{txn.currency} {txn.fee:,.2f}"),
        ("VAT",          f"{txn.currency} {txn.vat:,.2f}"),
        ("Total",        f"{txn.currency} {txn.total:,.2f}"),
        ("Balance After",f"{txn.currency} {txn.balance_after:,.2f}"),
        ("Status",       txn.status.title()),
        ("Date",         txn.created_at.strftime("%d %b %Y %I:%M %p")),
        ("Description",  txn.description or "—"),
    ]

    y = h - 120
    for label, value in fields:
        c.setFont("Helvetica-Bold", 10)
        c.drawString(50, y, f"{label}:")
        c.setFont("Helvetica", 10)
        c.drawString(200, y, str(value))
        y -= 22

    c.setFont("Helvetica-Oblique", 9)
    c.drawString(50, 50, "This is a system-generated receipt — no signature required.")
    c.save()
    buf.seek(0)

    response = make_response(buf.read())
    response.headers["Content-Type"]        = "application/pdf"
    response.headers["Content-Disposition"] = f"attachment; filename=receipt_{txn.reference}.pdf"
    return response


@transactions_bp.route("/analyse", methods=["POST"])
@jwt_required()
def ai_analyse():
    """
    Use Groq AI to analyse recent spending for the authenticated user.
    ---
    tags: [Transactions]
    security: [{Bearer: []}]
    parameters:
      - in: body
        schema:
          properties:
            account_id: {type: string}
            limit:      {type: integer, default: 30}
    responses:
      200: {description: AI analysis summary}
    """
    user_id     = get_jwt_identity()
    account_ids = _user_account_ids(user_id)
    data        = request.get_json() or {}
    limit       = min(data.get("limit", 30), 100)

    q = Transaction.query.filter(
        Transaction.account_id.in_(account_ids),
        Transaction.direction == "debit",
        Transaction.status == "success",
    ).order_by(Transaction.created_at.desc()).limit(limit).all()

    if not q:
        return success({"analysis": "No transactions found to analyse."})

    # Build a compact summary list for the AI prompt
    txn_list = [
        {
            "type":   t.type,
            "amount": float(t.amount),
            "date":   t.created_at.strftime("%Y-%m-%d"),
            "desc":   t.description or t.narration or "",
        }
        for t in q
    ]

    try:
        analysis = analyse_transactions(txn_list)
        return success({"analysis": analysis, "transactions_analysed": len(txn_list)})
    except Exception as e:
        return error(f"AI analysis unavailable: {str(e)}", 503)
