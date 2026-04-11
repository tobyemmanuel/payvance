"""
app/api/admin/routes.py — Admin-only management endpoints.

Routes:
  GET    /api/v1/admin/users
  GET    /api/v1/admin/users/<id>
  POST   /api/v1/admin/users/<id>/suspend
  POST   /api/v1/admin/users/<id>/unsuspend
  DELETE /api/v1/admin/users/<id>
  GET    /api/v1/admin/transactions
  POST   /api/v1/admin/topup
  GET    /api/v1/admin/settings
  POST   /api/v1/admin/settings
  PUT    /api/v1/admin/settings/<key>
  DELETE /api/v1/admin/settings/<key>
  GET    /api/v1/admin/loans
  PUT    /api/v1/admin/loans/<id>
  GET    /api/v1/admin/dashboard
"""

from decimal import Decimal
from flask import Blueprint, request
from flask_jwt_extended import get_jwt_identity

from app import db
from app.models.user import User
from app.models.account import Account
from app.models.transaction import Transaction
from app.models.admin_setting import AdminSetting
from app.models.loan import Loan
from app.schemas.user_schema import UserSchema
from app.schemas.transaction_schema import TransactionSchema, AdminSettingSchema, AccountSchema
from app.utils.responses import success, error, paginated
from app.utils.security import admin_required, generate_reference
from app.utils.pagination import paginate
from app.core.email.service import send_suspension_email, send_loan_status_email

admin_bp        = Blueprint("admin", __name__)
user_schema     = UserSchema()
users_schema    = UserSchema(many=True)
txn_schema      = TransactionSchema(many=True)
setting_schema  = AdminSettingSchema()
account_schema  = AccountSchema()


# ── User Management ───────────────────────────────────────────────────────────

@admin_bp.route("/users", methods=["GET"])
@admin_required
def list_users():
    """List all users with optional search and filters.
    ---
    tags: [Admin]
    security: [{Bearer: []}]
    parameters:
      - {in: query, name: search, type: string}
      - {in: query, name: role, type: string}
      - {in: query, name: suspended, type: boolean}
      - {in: query, name: page, type: integer}
    responses:
      200: {description: Paginated user list}
    """
    q = User.query

    search    = request.args.get("search")
    role      = request.args.get("role")
    suspended = request.args.get("suspended")

    if search:
        like = f"%{search}%"
        q = q.filter(
            (User.email.ilike(like)) |
            (User.first_name.ilike(like)) |
            (User.last_name.ilike(like))
        )
    if role:
        q = q.filter(User.role == role)
    if suspended is not None:
        q = q.filter(User.is_suspended == (suspended.lower() == "true"))

    q = q.order_by(User.created_at.desc())
    items, total, page, page_size = paginate(q)
    return paginated(users_schema.dump(items), total, page, page_size)


@admin_bp.route("/users/<string:user_id>", methods=["GET"])
@admin_required
def get_user(user_id):
    """Get a single user's full details.
    ---
    tags: [Admin]
    security: [{Bearer: []}]
    responses:
      200: {description: User detail}
      404: {description: Not found}
    """
    user = User.query.get(user_id)
    if not user:
        return error("User not found", 404)
    data          = user_schema.dump(user)
    data["accounts"] = AccountSchema(many=True).dump(user.accounts)
    return success(data)


@admin_bp.route("/users/<string:user_id>/suspend", methods=["POST"])
@admin_required
def suspend_user(user_id):
    """Suspend a user account and notify them via email.
    ---
    tags: [Admin]
    security: [{Bearer: []}]
    parameters:
      - in: body
        schema:
          properties:
            reason: {type: string}
    responses:
      200: {description: User suspended}
    """
    user = User.query.get(user_id)
    if not user:
        return error("User not found", 404)
    if user.role == "admin":
        return error("Cannot suspend an admin account", 400)

    data              = request.get_json() or {}
    reason            = data.get("reason", "Policy violation")
    user.is_suspended = True
    user.suspension_reason = reason
    db.session.commit()

    try:
        send_suspension_email(user, reason)
    except Exception:
        pass

    return success(message=f"User {user.email} suspended")


@admin_bp.route("/users/<string:user_id>/unsuspend", methods=["POST"])
@admin_required
def unsuspend_user(user_id):
    """Lift a suspension from a user account.
    ---
    tags: [Admin]
    security: [{Bearer: []}]
    responses:
      200: {description: Suspension lifted}
    """
    user = User.query.get(user_id)
    if not user:
        return error("User not found", 404)

    user.is_suspended      = False
    user.suspension_reason = None
    db.session.commit()
    return success(message=f"Suspension lifted for {user.email}")


@admin_bp.route("/users/<string:user_id>", methods=["DELETE"])
@admin_required
def delete_user(user_id):
    """Permanently delete a user and all associated data.
    ---
    tags: [Admin]
    security: [{Bearer: []}]
    responses:
      200: {description: User deleted}
    """
    user = User.query.get(user_id)
    if not user:
        return error("User not found", 404)
    if user.role == "admin":
        return error("Cannot delete an admin account", 400)

    db.session.delete(user)
    db.session.commit()
    return success(message="User deleted permanently")


# ── Transaction Oversight ──────────────────────────────────────────────────────

@admin_bp.route("/transactions", methods=["GET"])
@admin_required
def list_transactions():
    """View all transactions across all users.
    ---
    tags: [Admin]
    security: [{Bearer: []}]
    parameters:
      - {in: query, name: type, type: string}
      - {in: query, name: status, type: string}
      - {in: query, name: direction, type: string}
      - {in: query, name: user_id, type: string}
      - {in: query, name: from_date, type: string, format: date}
      - {in: query, name: to_date,   type: string, format: date}
    responses:
      200: {description: Paginated transactions}
    """
    from datetime import datetime as dt
    q = Transaction.query.join(Account)

    txn_type  = request.args.get("type")
    status    = request.args.get("status")
    direction = request.args.get("direction")
    user_id   = request.args.get("user_id")
    from_date = request.args.get("from_date")
    to_date   = request.args.get("to_date")

    if txn_type:  q = q.filter(Transaction.type == txn_type)
    if status:    q = q.filter(Transaction.status == status)
    if direction: q = q.filter(Transaction.direction == direction)
    if user_id:   q = q.filter(Account.user_id == user_id)
    if from_date:
        q = q.filter(Transaction.created_at >= dt.fromisoformat(from_date))
    if to_date:
        q = q.filter(Transaction.created_at <= dt.fromisoformat(to_date))

    q = q.order_by(Transaction.created_at.desc())
    items, total, page, page_size = paginate(q)
    return paginated(txn_schema.dump(items), total, page, page_size)


# ── Admin Top-Up ──────────────────────────────────────────────────────────────

@admin_bp.route("/topup", methods=["POST"])
@admin_required
def admin_topup():
    """Credit a user account (admin top-up / reversal).
    ---
    tags: [Admin]
    security: [{Bearer: []}]
    parameters:
      - in: body
        schema:
          required: [account_number, amount, narration]
          properties:
            account_number: {type: string}
            amount:         {type: number}
            narration:      {type: string}
    responses:
      200: {description: Account credited}
    """
    data   = request.get_json() or {}
    acct   = Account.query.filter_by(account_number=data.get("account_number")).first()
    if not acct:
        return error("Account not found", 404)

    amount = Decimal(str(data.get("amount", 0)))
    if amount <= 0:
        return error("Amount must be positive", 400)

    ref = generate_reference("TOPUP")
    bal_before     = acct.balance
    acct.balance   += amount
    acct.ledger_balance += amount

    txn = Transaction(
        reference     = ref,
        account_id    = acct.id,
        type          = "admin_topup",
        amount        = amount,
        fee           = Decimal("0"),
        vat           = Decimal("0"),
        total         = amount,
        direction     = "credit",
        balance_before= bal_before,
        balance_after = acct.balance,
        description   = data.get("narration", "Admin top-up"),
        narration     = data.get("narration", "Admin top-up"),
    )
    db.session.add(txn)
    db.session.commit()

    return success({
        "reference":    ref,
        "amount":       str(amount),
        "new_balance":  str(acct.balance),
    }, "Account credited successfully")


# ── Settings Management ───────────────────────────────────────────────────────

@admin_bp.route("/settings", methods=["GET"])
@admin_required
def list_settings():
    """List all configurable admin settings (VAT, fees, limits…).
    ---
    tags: [Admin]
    security: [{Bearer: []}]
    responses:
      200: {description: Settings list}
    """
    group    = request.args.get("group")
    q        = AdminSetting.query
    if group:
        q = q.filter(AdminSetting.group == group)
    settings = q.order_by(AdminSetting.group, AdminSetting.key).all()
    return success([{"key": s.key, "value": s.value, "label": s.label, "group": s.group} for s in settings])


@admin_bp.route("/settings", methods=["POST"])
@admin_required
def create_setting():
    """Create a new admin setting.
    ---
    tags: [Admin]
    security: [{Bearer: []}]
    parameters:
      - in: body
        schema:
          required: [key, value]
          properties:
            key:   {type: string}
            value: {type: string}
            label: {type: string}
            group: {type: string}
    responses:
      201: {description: Setting created}
    """
    data   = request.get_json() or {}
    errors = AdminSettingSchema().validate(data)
    if errors:
        return error("Validation failed", 400, errors)

    if AdminSetting.query.filter_by(key=data["key"]).first():
        return error("Setting key already exists. Use PUT to update.", 400)

    admin_id = get_jwt_identity()
    setting  = AdminSetting(
        key        = data["key"],
        value      = data["value"],
        label      = data.get("label"),
        group      = data.get("group", "general"),
        updated_by = admin_id,
    )
    db.session.add(setting)
    db.session.commit()
    return success({"key": setting.key, "value": setting.value}, "Setting created", 201)


@admin_bp.route("/settings/<string:key>", methods=["PUT"])
@admin_required
def update_setting(key):
    """Update an existing admin setting value.
    ---
    tags: [Admin]
    security: [{Bearer: []}]
    parameters:
      - {in: path, name: key, type: string}
      - in: body
        schema:
          required: [value]
          properties:
            value: {type: string}
    responses:
      200: {description: Setting updated}
    """
    setting = AdminSetting.query.filter_by(key=key).first()
    if not setting:
        return error("Setting not found", 404)

    data            = request.get_json() or {}
    setting.value   = data.get("value", setting.value)
    setting.label   = data.get("label", setting.label)
    setting.updated_by = get_jwt_identity()
    db.session.commit()
    return success({"key": setting.key, "value": setting.value}, "Setting updated")


@admin_bp.route("/settings/<string:key>", methods=["DELETE"])
@admin_required
def delete_setting(key):
    """Delete an admin setting.
    ---
    tags: [Admin]
    security: [{Bearer: []}]
    responses:
      200: {description: Setting deleted}
    """
    setting = AdminSetting.query.filter_by(key=key).first()
    if not setting:
        return error("Setting not found", 404)
    db.session.delete(setting)
    db.session.commit()
    return success(message=f"Setting '{key}' deleted")


# ── Loan Management ───────────────────────────────────────────────────────────

@admin_bp.route("/loans", methods=["GET"])
@admin_required
def list_loans():
    """List all loan applications across all users.
    ---
    tags: [Admin]
    security: [{Bearer: []}]
    parameters:
      - {in: query, name: status, type: string}
    responses:
      200: {description: Paginated loans}
    """
    q      = Loan.query
    status = request.args.get("status")
    if status:
        q = q.filter(Loan.status == status)
    q = q.order_by(Loan.created_at.desc())
    items, total, page, page_size = paginate(q)
    data = [{
        "id": l.id, "user_id": l.user_id,
        "amount_requested": str(l.amount_requested),
        "amount_approved":  str(l.amount_approved) if l.amount_approved else None,
        "status": l.status, "tenure_months": l.tenure_months,
        "interest_rate": str(l.interest_rate),
        "created_at": l.created_at.isoformat(),
    } for l in items]
    return paginated(data, total, page, page_size)


@admin_bp.route("/loans/<string:loan_id>", methods=["PUT"])
@admin_required
def update_loan(loan_id):
    """Approve, reject, or disburse a loan.
    ---
    tags: [Admin]
    security: [{Bearer: []}]
    parameters:
      - {in: path, name: loan_id, type: string}
      - in: body
        schema:
          required: [action]
          properties:
            action:          {type: string, enum: [approve, reject, disburse]}
            amount_approved: {type: number}
    responses:
      200: {description: Loan status updated}
    """
    from datetime import datetime, timedelta
    loan   = Loan.query.get(loan_id)
    if not loan:
        return error("Loan not found", 404)

    data   = request.get_json() or {}
    action = data.get("action")
    admin  = get_jwt_identity()

    if action == "approve":
        loan.status          = "approved"
        loan.amount_approved = Decimal(str(data.get("amount_approved", loan.amount_requested)))
        loan.approved_by     = admin
        loan.approved_at     = datetime.utcnow()

    elif action == "reject":
        loan.status = "rejected"

    elif action == "disburse":
        if loan.status != "approved":
            return error("Only approved loans can be disbursed", 400)
        acct = Account.query.get(loan.account_id)
        if not acct:
            return error("Account not found", 404)

        amt  = loan.amount_approved
        ref  = generate_reference("LOAN")
        bal_before         = acct.balance
        acct.balance      += amt
        acct.ledger_balance += amt

        txn = Transaction(
            reference     = ref,
            account_id    = acct.id,
            type          = "loan_disbursement",
            amount        = amt,
            fee           = Decimal("0"),
            vat           = Decimal("0"),
            total         = amt,
            direction     = "credit",
            balance_before= bal_before,
            balance_after = acct.balance,
            description   = f"Loan disbursement — {loan.id}",
        )
        db.session.add(txn)

        loan.status          = "disbursed"
        loan.amount_disbursed = amt
        loan.outstanding     = amt
        loan.disbursed_at    = datetime.utcnow()
        loan.due_date        = datetime.utcnow() + timedelta(days=30 * loan.tenure_months)
    else:
        return error("Invalid action. Use: approve | reject | disburse", 400)

    db.session.commit()

    try:
        user = User.query.get(loan.user_id)
        if user:
            send_loan_status_email(user, loan)
    except Exception:
        pass

    return success({"loan_id": loan.id, "status": loan.status}, f"Loan {action}d successfully")


# ── Dashboard Stats ───────────────────────────────────────────────────────────

@admin_bp.route("/dashboard", methods=["GET"])
@admin_required
def dashboard():
    """High-level admin dashboard statistics.
    ---
    tags: [Admin]
    security: [{Bearer: []}]
    responses:
      200: {description: Dashboard stats}
    """
    from sqlalchemy import func
    total_users       = User.query.count()
    active_users      = User.query.filter_by(is_active=True, is_suspended=False).count()
    suspended_users   = User.query.filter_by(is_suspended=True).count()
    total_accounts    = Account.query.count()
    total_txns        = Transaction.query.count()
    total_volume      = db.session.query(func.sum(Transaction.amount)).filter_by(direction="debit", status="success").scalar() or 0
    pending_loans     = Loan.query.filter_by(status="pending").count()

    return success({
        "users":         {"total": total_users, "active": active_users, "suspended": suspended_users},
        "accounts":      {"total": total_accounts},
        "transactions":  {"total": total_txns, "total_volume": str(total_volume)},
        "loans":         {"pending": pending_loans},
    })
