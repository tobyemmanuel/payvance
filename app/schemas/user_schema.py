"""
app/schemas/user_schema.py — Marshmallow schemas for User serialisation/validation.
"""

from marshmallow import Schema, fields, validate, validates, ValidationError


class RegisterSchema(Schema):
    first_name = fields.Str(required=True, validate=validate.Length(min=1, max=100))
    last_name  = fields.Str(required=True, validate=validate.Length(min=1, max=100))
    email      = fields.Email(required=True)
    phone      = fields.Str(load_default=None, validate=validate.Length(min=7, max=20))
    password   = fields.Str(required=True, validate=validate.Length(min=8, max=128), load_only=True)


class LoginSchema(Schema):
    email    = fields.Email(required=True)
    password = fields.Str(required=True, load_only=True)
    otp      = fields.Str(load_default=None)  # for 2FA


class ChangePasswordSchema(Schema):
    current_password = fields.Str(required=True, load_only=True)
    new_password     = fields.Str(required=True, validate=validate.Length(min=8), load_only=True)


class ForgotPasswordSchema(Schema):
    email = fields.Email(required=True)


class ResetPasswordSchema(Schema):
    token        = fields.Str(required=True)
    new_password = fields.Str(required=True, validate=validate.Length(min=8), load_only=True)


class UpdateProfileSchema(Schema):
    first_name    = fields.Str(validate=validate.Length(min=1, max=100))
    last_name     = fields.Str(validate=validate.Length(min=1, max=100))
    phone         = fields.Str(validate=validate.Length(min=7, max=20))
    address       = fields.Str()
    date_of_birth = fields.Date()


class SetPinSchema(Schema):
    pin     = fields.Str(required=True, validate=validate.Length(min=4, max=6), load_only=True)
    confirm = fields.Str(required=True, load_only=True)


class UserSchema(Schema):
    """Read-only serialisation of a User object."""
    id           = fields.Str(dump_only=True)
    email        = fields.Email(dump_only=True)
    phone        = fields.Str(dump_only=True)
    first_name   = fields.Str(dump_only=True)
    last_name    = fields.Str(dump_only=True)
    full_name    = fields.Str(dump_only=True)
    role         = fields.Str(dump_only=True)
    is_active    = fields.Bool(dump_only=True)
    is_verified  = fields.Bool(dump_only=True)
    is_suspended = fields.Bool(dump_only=True)
    is_2fa_enabled = fields.Bool(dump_only=True)
    avatar_url   = fields.Str(dump_only=True)
    created_at   = fields.DateTime(dump_only=True)
    last_login   = fields.DateTime(dump_only=True)
