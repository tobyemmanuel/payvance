"""
app/api/users/routes.py — Authenticated user self-service endpoints.

Routes:
  GET    /api/v1/users/me
  PUT    /api/v1/users/me
  POST   /api/v1/users/me/avatar
  POST   /api/v1/users/me/change-password
  POST   /api/v1/users/me/set-pin
  GET    /api/v1/users/me/accounts
  DELETE /api/v1/users/me
"""

from flask import Blueprint, request
from flask_jwt_extended import jwt_required, get_jwt_identity

from app import db, bcrypt
from app.models.user import User
from app.schemas.user_schema import UpdateProfileSchema, ChangePasswordSchema, SetPinSchema, UserSchema
from app.schemas.transaction_schema import AccountSchema
from app.utils.responses import success, error
from app.utils.uploads import save_image, delete_file
from app.utils.security import check_suspended

users_bp         = Blueprint("users", __name__)
profile_schema   = UpdateProfileSchema()
pw_schema        = ChangePasswordSchema()
pin_schema       = SetPinSchema()
user_out_schema  = UserSchema()
account_schema   = AccountSchema(many=True)


@users_bp.route("/me", methods=["GET"])
@jwt_required()
def get_me():
    """Get the authenticated user's profile.
    ---
    tags: [Users]
    security: [{Bearer: []}]
    responses:
      200: {description: User profile}
    """
    user = User.query.get(get_jwt_identity())
    if not user:
        return error("User not found", 404)
    return success(user_out_schema.dump(user))


@users_bp.route("/me", methods=["PUT"])
@jwt_required()
@check_suspended
def update_me():
    """Update profile fields (name, phone, address, DOB).
    ---
    tags: [Users]
    security: [{Bearer: []}]
    parameters:
      - in: body
        schema:
          properties:
            first_name:    {type: string}
            last_name:     {type: string}
            phone:         {type: string}
            address:       {type: string}
            date_of_birth: {type: string, format: date}
    responses:
      200: {description: Profile updated}
    """
    user   = User.query.get(get_jwt_identity())
    data   = request.get_json() or {}
    errors = profile_schema.validate(data)
    if errors:
        return error("Validation failed", 400, errors)

    for field in ("first_name", "last_name", "phone", "address", "date_of_birth"):
        if field in data:
            setattr(user, field, data[field])

    db.session.commit()
    return success(user_out_schema.dump(user), "Profile updated")


@users_bp.route("/me/avatar", methods=["POST"])
@jwt_required()
@check_suspended
def upload_avatar():
    """Upload a profile picture (multipart/form-data, field: avatar).
    ---
    tags: [Users]
    security: [{Bearer: []}]
    consumes: [multipart/form-data]
    parameters:
      - in: formData
        name: avatar
        type: file
    responses:
      200: {description: Avatar updated}
    """
    user = User.query.get(get_jwt_identity())
    if "avatar" not in request.files:
        return error("No file provided", 400)

    try:
        # Remove old avatar from disk
        if user.avatar_url:
            delete_file(user.avatar_url)

        url = save_image(request.files["avatar"], subfolder="avatars")
        user.avatar_url = url
        db.session.commit()
        return success({"avatar_url": url}, "Avatar updated")
    except ValueError as e:
        return error(str(e), 400)


@users_bp.route("/me/change-password", methods=["POST"])
@jwt_required()
def change_password():
    """Change the authenticated user's password.
    ---
    tags: [Users]
    security: [{Bearer: []}]
    parameters:
      - in: body
        schema:
          required: [current_password, new_password]
          properties:
            current_password: {type: string}
            new_password:     {type: string}
    responses:
      200: {description: Password changed}
      400: {description: Incorrect current password}
    """
    user   = User.query.get(get_jwt_identity())
    data   = request.get_json() or {}
    errors = pw_schema.validate(data)
    if errors:
        return error("Validation failed", 400, errors)

    if not bcrypt.check_password_hash(user.password_hash, data["current_password"]):
        return error("Current password is incorrect", 400)

    user.password_hash = bcrypt.generate_password_hash(data["new_password"]).decode("utf-8")
    db.session.commit()
    return success(message="Password changed successfully")


@users_bp.route("/me/set-pin", methods=["POST"])
@jwt_required()
@check_suspended
def set_transaction_pin():
    """Set or update the 4–6 digit transaction PIN.
    ---
    tags: [Users]
    security: [{Bearer: []}]
    parameters:
      - in: body
        schema:
          required: [pin, confirm]
          properties:
            pin:     {type: string}
            confirm: {type: string}
    responses:
      200: {description: PIN set}
      400: {description: PINs do not match}
    """
    user   = User.query.get(get_jwt_identity())
    data   = request.get_json() or {}
    errors = pin_schema.validate(data)
    if errors:
        return error("Validation failed", 400, errors)

    if data["pin"] != data["confirm"]:
        return error("PINs do not match", 400)

    user.transaction_pin_hash = bcrypt.generate_password_hash(data["pin"]).decode("utf-8")
    db.session.commit()
    return success(message="Transaction PIN set successfully")


@users_bp.route("/me/accounts", methods=["GET"])
@jwt_required()
def my_accounts():
    """List all accounts belonging to the authenticated user.
    ---
    tags: [Users]
    security: [{Bearer: []}]
    responses:
      200: {description: List of accounts}
    """
    user = User.query.get(get_jwt_identity())
    return success(account_schema.dump(user.accounts))
