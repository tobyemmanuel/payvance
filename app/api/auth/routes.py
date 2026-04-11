"""
app/api/auth/routes.py — Authentication endpoints.

Routes:
  POST /api/v1/auth/register
  POST /api/v1/auth/login
  POST /api/v1/auth/logout
  GET  /api/v1/auth/verify-email/<token>
  POST /api/v1/auth/forgot-password
  POST /api/v1/auth/reset-password
  POST /api/v1/auth/refresh
  POST /api/v1/auth/2fa/setup
  POST /api/v1/auth/2fa/verify
  POST /api/v1/auth/2fa/disable
"""

from flask import Blueprint, request
from flask_jwt_extended import (
    create_access_token, create_refresh_token,
    jwt_required, get_jwt_identity, get_jwt
)
from datetime import datetime, timedelta

from app import db, bcrypt, limiter
from app.models.user import User
from app.models.account import Account
from app.schemas.user_schema import RegisterSchema, LoginSchema, ForgotPasswordSchema, ResetPasswordSchema
from app.utils.responses import success, error
from app.utils.security import generate_token, get_client_ip
from app.core.email.service import send_verification_email, send_password_reset_email, send_welcome_email

auth_bp = Blueprint("auth", __name__)

register_schema      = RegisterSchema()
login_schema         = LoginSchema()
forgot_schema        = ForgotPasswordSchema()
reset_schema         = ResetPasswordSchema()


# ── Register ──────────────────────────────────────────────────────────────────

@auth_bp.route("/register", methods=["POST"])
@limiter.limit("10 per hour")
def register():
    """
    Register a new user account.
    ---
    tags: [Auth]
    parameters:
      - in: body
        schema:
          required: [first_name, last_name, email, password]
          properties:
            first_name: {type: string}
            last_name:  {type: string}
            email:      {type: string}
            phone:      {type: string}
            password:   {type: string}
    responses:
      201:
        description: User registered successfully
      400:
        description: Validation error or email taken
    """
    data   = request.get_json() or {}
    errors = register_schema.validate(data)
    if errors:
        return error("Validation failed", 400, errors)

    if User.query.filter_by(email=data["email"].lower()).first():
        return error("Email already registered", 400)

    hashed_pw = bcrypt.generate_password_hash(data["password"]).decode("utf-8")
    token     = generate_token()

    user = User(
        first_name=data["first_name"],
        last_name=data["last_name"],
        email=data["email"].lower(),
        phone=data.get("phone"),
        password_hash=hashed_pw,
        email_verification_token=token,
    )
    db.session.add(user)
    db.session.flush()  # get user.id before commit

    # Auto-create a default savings account
    account = Account(
        user_id=user.id,
        account_name=user.full_name,
        account_type="savings",
    )
    db.session.add(account)
    db.session.commit()

    # Send emails (in a real app, dispatch these as Celery tasks)
    try:
        send_welcome_email(user)
        send_verification_email(user, token)
    except Exception:
        pass  # don't fail registration if email is misconfigured

    return success({"user_id": user.id}, "Registration successful. Check your email to verify.", 201)


# ── Login ─────────────────────────────────────────────────────────────────────

@auth_bp.route("/login", methods=["POST"])
@limiter.limit("20 per hour")
def login():
    """
    Login with email + password. Returns JWT access & refresh tokens.
    ---
    tags: [Auth]
    parameters:
      - in: body
        schema:
          required: [email, password]
          properties:
            email:    {type: string}
            password: {type: string}
            otp:      {type: string, description: TOTP code if 2FA is enabled}
    responses:
      200:
        description: Login successful
      401:
        description: Invalid credentials
      403:
        description: Account suspended or unverified
    """
    data   = request.get_json() or {}
    errors = login_schema.validate(data)
    if errors:
        return error("Validation failed", 400, errors)

    user = User.query.filter_by(email=data["email"].lower()).first()

    if not user or not bcrypt.check_password_hash(user.password_hash, data["password"]):
        return error("Invalid email or password", 401)

    if user.is_suspended:
        return error(f"Account suspended: {user.suspension_reason}", 403)

    if not user.is_active:
        return error("Account is inactive. Contact support.", 403)

    # 2FA check
    if user.is_2fa_enabled:
        otp = data.get("otp")
        if not otp:
            return success({"requires_2fa": True}, "OTP required", 200)
        import pyotp
        totp = pyotp.TOTP(user.totp_secret)
        if not totp.verify(otp, valid_window=1):
            return error("Invalid OTP code", 401)

    # Update last login
    user.last_login = datetime.utcnow()
    db.session.commit()

    access_token  = create_access_token(identity=user.id)
    refresh_token = create_refresh_token(identity=user.id)

    return success({
        "access_token":  access_token,
        "refresh_token": refresh_token,
        "user": {
            "id":       user.id,
            "email":    user.email,
            "name":     user.full_name,
            "role":     user.role,
            "verified": user.is_verified,
        }
    }, "Login successful")


# ── Refresh Token ─────────────────────────────────────────────────────────────

@auth_bp.route("/refresh", methods=["POST"])
@jwt_required(refresh=True)
def refresh():
    """Issue a new access token using the refresh token.
    ---
    tags: [Auth]
    security: [{Bearer: []}]
    responses:
      200: {description: New access token}
    """
    identity     = get_jwt_identity()
    access_token = create_access_token(identity=identity)
    return success({"access_token": access_token}, "Token refreshed")


# ── Email Verification ────────────────────────────────────────────────────────

@auth_bp.route("/verify-email/<string:token>", methods=["GET"])
def verify_email(token):
    """Verify user email address via the emailed token.
    ---
    tags: [Auth]
    parameters:
      - in: path
        name: token
        type: string
    responses:
      200: {description: Email verified}
      400: {description: Invalid or expired token}
    """
    user = User.query.filter_by(email_verification_token=token).first()
    if not user:
        return error("Invalid or expired verification token", 400)

    user.is_verified = True
    user.email_verification_token = None
    db.session.commit()
    return success(message="Email verified successfully")


# ── Forgot Password ───────────────────────────────────────────────────────────

@auth_bp.route("/forgot-password", methods=["POST"])
@limiter.limit("5 per hour")
def forgot_password():
    """Request a password reset email.
    ---
    tags: [Auth]
    parameters:
      - in: body
        schema:
          required: [email]
          properties:
            email: {type: string}
    responses:
      200: {description: Reset email sent if account exists}
    """
    data   = request.get_json() or {}
    errors = forgot_schema.validate(data)
    if errors:
        return error("Validation failed", 400, errors)

    user = User.query.filter_by(email=data["email"].lower()).first()
    # Always respond 200 to prevent email enumeration
    if user:
        token = generate_token()
        user.password_reset_token   = token
        user.password_reset_expires = datetime.utcnow() + timedelta(hours=1)
        db.session.commit()
        try:
            send_password_reset_email(user, token)
        except Exception:
            pass

    return success(message="If that email exists, a reset link has been sent.")


# ── Reset Password ────────────────────────────────────────────────────────────

@auth_bp.route("/reset-password", methods=["POST"])
def reset_password():
    """Reset password using the token from the reset email.
    ---
    tags: [Auth]
    parameters:
      - in: body
        schema:
          required: [token, new_password]
          properties:
            token:        {type: string}
            new_password: {type: string}
    responses:
      200: {description: Password reset successful}
      400: {description: Invalid/expired token}
    """
    data   = request.get_json() or {}
    errors = reset_schema.validate(data)
    if errors:
        return error("Validation failed", 400, errors)

    user = User.query.filter(
        User.password_reset_token == data["token"],
        User.password_reset_expires > datetime.utcnow(),
    ).first()

    if not user:
        return error("Invalid or expired reset token", 400)

    user.password_hash          = bcrypt.generate_password_hash(data["new_password"]).decode("utf-8")
    user.password_reset_token   = None
    user.password_reset_expires = None
    db.session.commit()
    return success(message="Password reset successfully. Please login.")


# ── 2FA Setup ─────────────────────────────────────────────────────────────────

@auth_bp.route("/2fa/setup", methods=["POST"])
@jwt_required()
def setup_2fa():
    """Generate a TOTP secret and QR code URI for the user to scan.
    ---
    tags: [Auth]
    security: [{Bearer: []}]
    responses:
      200: {description: TOTP secret and provisioning URI}
    """
    import pyotp, qrcode, io, base64
    from flask import current_app

    user_id = get_jwt_identity()
    user    = User.query.get(user_id)
    if not user:
        return error("User not found", 404)

    secret = pyotp.random_base32()
    user.totp_secret = secret
    db.session.commit()

    totp = pyotp.TOTP(secret)
    uri  = totp.provisioning_uri(
        name=user.email,
        issuer_name=current_app.config["TOTP_ISSUER"]
    )

    # Generate QR code as base64 PNG
    qr  = qrcode.make(uri)
    buf = io.BytesIO()
    qr.save(buf, format="PNG")
    qr_b64 = base64.b64encode(buf.getvalue()).decode()

    return success({
        "secret":      secret,
        "qr_code_uri": uri,
        "qr_code_png": f"data:image/png;base64,{qr_b64}",
    }, "Scan the QR code with your authenticator app, then verify with /2fa/verify")


@auth_bp.route("/2fa/verify", methods=["POST"])
@jwt_required()
def verify_2fa():
    """Confirm the TOTP code to enable 2FA on the account.
    ---
    tags: [Auth]
    security: [{Bearer: []}]
    parameters:
      - in: body
        schema:
          required: [otp]
          properties:
            otp: {type: string}
    responses:
      200: {description: 2FA enabled}
      400: {description: Invalid OTP}
    """
    import pyotp
    user_id = get_jwt_identity()
    user    = User.query.get(user_id)
    data    = request.get_json() or {}
    otp     = data.get("otp", "")

    if not user or not user.totp_secret:
        return error("Run /2fa/setup first", 400)

    totp = pyotp.TOTP(user.totp_secret)
    if not totp.verify(otp, valid_window=1):
        return error("Invalid OTP code", 400)

    user.is_2fa_enabled = True
    db.session.commit()
    return success(message="2FA enabled successfully")


@auth_bp.route("/2fa/disable", methods=["POST"])
@jwt_required()
def disable_2fa():
    """Disable 2FA for the authenticated user.
    ---
    tags: [Auth]
    security: [{Bearer: []}]
    responses:
      200: {description: 2FA disabled}
    """
    user_id = get_jwt_identity()
    user    = User.query.get(user_id)
    if not user:
        return error("User not found", 404)

    user.is_2fa_enabled = False
    user.totp_secret    = None
    db.session.commit()
    return success(message="2FA disabled")
