"""
app/api/cards/routes.py — Virtual card management.
"""

from datetime import date, timedelta
from flask import Blueprint, request
from flask_jwt_extended import jwt_required, get_jwt_identity

from app import db, bcrypt
from app.models.card import Card
from app.models.account import Account
from app.utils.responses import success, error
from app.utils.security import check_suspended

cards_bp = Blueprint("cards", __name__)


@cards_bp.route("/", methods=["GET"])
@jwt_required()
def list_cards():
    """List all cards for the authenticated user.
    ---
    tags: [Cards]
    security: [{Bearer: []}]
    responses:
      200: {description: Cards list}
    """
    user_id = get_jwt_identity()
    cards   = Card.query.filter_by(user_id=user_id).all()
    return success([{
        "id": c.id, "card_number_masked": c.card_number_masked,
        "card_type": c.card_type, "brand": c.brand,
        "expiry_date": str(c.expiry_date), "status": c.status,
        "daily_limit": str(c.daily_limit),
    } for c in cards])


@cards_bp.route("/", methods=["POST"])
@jwt_required()
@check_suspended
def create_card():
    """Create a new virtual card linked to an account.
    ---
    tags: [Cards]
    security: [{Bearer: []}]
    parameters:
      - in: body
        schema:
          required: [account_id]
          properties:
            account_id: {type: string}
            brand:      {type: string, enum: [visa, mastercard]}
    responses:
      201: {description: Card created}
    """
    user_id = get_jwt_identity()
    data    = request.get_json() or {}
    acct    = Account.query.filter_by(id=data.get("account_id"), user_id=user_id).first()
    if not acct:
        return error("Account not found", 404)

    card = Card(
        user_id    = user_id,
        account_id = acct.id,
        brand      = data.get("brand", "visa"),
        expiry_date= date.today() + timedelta(days=365 * 3),
    )
    db.session.add(card)
    db.session.commit()
    return success({"id": card.id, "card_number_masked": card.card_number_masked, "brand": card.brand}, "Card created", 201)


@cards_bp.route("/<string:card_id>/freeze", methods=["POST"])
@jwt_required()
def freeze_card(card_id):
    """Freeze or unfreeze a card.
    ---
    tags: [Cards]
    security: [{Bearer: []}]
    parameters:
      - in: body
        schema:
          properties:
            freeze: {type: boolean}
    responses:
      200: {description: Card status updated}
    """
    user_id = get_jwt_identity()
    card    = Card.query.filter_by(id=card_id, user_id=user_id).first()
    if not card:
        return error("Card not found", 404)
    data        = request.get_json() or {}
    freeze      = data.get("freeze", True)
    card.status = "frozen" if freeze else "active"
    db.session.commit()
    return success({"status": card.status}, f"Card {'frozen' if freeze else 'unfrozen'}")


@cards_bp.route("/<string:card_id>", methods=["DELETE"])
@jwt_required()
def terminate_card(card_id):
    """Permanently terminate (delete) a card.
    ---
    tags: [Cards]
    security: [{Bearer: []}]
    responses:
      200: {description: Card terminated}
    """
    user_id = get_jwt_identity()
    card    = Card.query.filter_by(id=card_id, user_id=user_id).first()
    if not card:
        return error("Card not found", 404)
    card.status = "terminated"
    db.session.commit()
    return success(message="Card terminated")
