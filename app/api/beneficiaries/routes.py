"""
app/api/beneficiaries/routes.py — Saved transfer recipients (CRUD).
"""

from flask import Blueprint, request
from flask_jwt_extended import jwt_required, get_jwt_identity

from app import db
from app.models.beneficiary import Beneficiary
from app.utils.responses import success, error

beneficiaries_bp = Blueprint("beneficiaries", __name__)


@beneficiaries_bp.route("/", methods=["GET"])
@jwt_required()
def list_beneficiaries():
    """List all saved beneficiaries.
    ---
    tags: [Beneficiaries]
    security: [{Bearer: []}]
    responses:
      200: {description: Beneficiaries list}
    """
    user_id = get_jwt_identity()
    # Demonstrate header inspection — optional custom header
    sort_by     = request.headers.get("X-Sort-By", "created_at")
    favorite    = request.args.get("favorite")
    q           = Beneficiary.query.filter_by(user_id=user_id)
    if favorite:
        q = q.filter_by(is_favorite=(favorite.lower() == "true"))
    items = q.order_by(Beneficiary.created_at.desc()).all()
    return success([{
        "id": b.id, "account_number": b.account_number,
        "account_name": b.account_name, "bank_name": b.bank_name,
        "nickname": b.nickname, "is_favorite": b.is_favorite,
    } for b in items])


@beneficiaries_bp.route("/", methods=["POST"])
@jwt_required()
def add_beneficiary():
    """Add a new beneficiary.
    ---
    tags: [Beneficiaries]
    security: [{Bearer: []}]
    parameters:
      - in: body
        schema:
          required: [account_number, account_name, bank_name]
          properties:
            account_number: {type: string}
            account_name:   {type: string}
            bank_name:      {type: string}
            bank_code:      {type: string}
            nickname:       {type: string}
    responses:
      201: {description: Beneficiary added}
    """
    user_id = get_jwt_identity()
    data    = request.get_json() or {}

    if not all(k in data for k in ("account_number", "account_name", "bank_name")):
        return error("account_number, account_name, and bank_name are required", 400)

    if Beneficiary.query.filter_by(user_id=user_id, account_number=data["account_number"]).first():
        return error("Beneficiary already saved", 400)

    b = Beneficiary(
        user_id        = user_id,
        account_number = data["account_number"],
        account_name   = data["account_name"],
        bank_name      = data["bank_name"],
        bank_code      = data.get("bank_code"),
        nickname       = data.get("nickname"),
    )
    db.session.add(b)
    db.session.commit()
    return success({"id": b.id}, "Beneficiary added", 201)


@beneficiaries_bp.route("/<string:ben_id>", methods=["PUT"])
@jwt_required()
def update_beneficiary(ben_id):
    """Update nickname or favorite status.
    ---
    tags: [Beneficiaries]
    security: [{Bearer: []}]
    responses:
      200: {description: Updated}
    """
    user_id = get_jwt_identity()
    b       = Beneficiary.query.filter_by(id=ben_id, user_id=user_id).first()
    if not b:
        return error("Beneficiary not found", 404)
    data         = request.get_json() or {}
    b.nickname   = data.get("nickname", b.nickname)
    b.is_favorite= data.get("is_favorite", b.is_favorite)
    db.session.commit()
    return success({"id": b.id, "nickname": b.nickname, "is_favorite": b.is_favorite})


@beneficiaries_bp.route("/<string:ben_id>", methods=["DELETE"])
@jwt_required()
def delete_beneficiary(ben_id):
    """Delete a saved beneficiary.
    ---
    tags: [Beneficiaries]
    security: [{Bearer: []}]
    responses:
      200: {description: Deleted}
    """
    user_id = get_jwt_identity()
    b       = Beneficiary.query.filter_by(id=ben_id, user_id=user_id).first()
    if not b:
        return error("Beneficiary not found", 404)
    db.session.delete(b)
    db.session.commit()
    return success(message="Beneficiary removed")
