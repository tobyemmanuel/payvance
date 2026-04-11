"""
app/utils/security.py — Security helpers: token generation, PIN hashing, RBAC decorators.
"""

import secrets
import functools
from flask import request, current_app
from flask_jwt_extended import verify_jwt_in_request, get_jwt_identity
from app.utils.responses import error


# ── RBAC decorators ───────────────────────────────────────────────────────────

def jwt_required_custom(fn):
    """Wraps JWT verification with a nicer error response."""
    @functools.wraps(fn)
    def wrapper(*args, **kwargs):
        try:
            verify_jwt_in_request()
        except Exception as e:
            return error(str(e), 401)
        return fn(*args, **kwargs)
    return wrapper


def admin_required(fn):
    """Restrict endpoint to users with role='admin'."""
    @functools.wraps(fn)
    def wrapper(*args, **kwargs):
        try:
            verify_jwt_in_request()
        except Exception as e:
            return error(str(e), 401)

        from app.models.user import User
        user_id = get_jwt_identity()
        user = User.query.get(user_id)
        if not user or user.role != "admin":
            return error("Admin access required", 403)
        return fn(*args, **kwargs)
    return wrapper


def check_suspended(fn):
    """Return 403 if the authenticated user is suspended."""
    @functools.wraps(fn)
    def wrapper(*args, **kwargs):
        from app.models.user import User
        user_id = get_jwt_identity()
        user = User.query.get(user_id)
        if user and user.is_suspended:
            return error("Your account has been suspended. Contact support.", 403)
        return fn(*args, **kwargs)
    return wrapper


# ── Token helpers ─────────────────────────────────────────────────────────────

def generate_token(length=32):
    """Generate a URL-safe random token."""
    return secrets.token_urlsafe(length)


def generate_reference(prefix="TXN"):
    """Generate a unique transaction reference."""
    return f"{prefix}-{secrets.token_hex(8).upper()}"


# ── Input sanitisation ────────────────────────────────────────────────────────

def get_client_ip():
    """Extract real client IP, respecting proxies."""
    return request.headers.get("X-Forwarded-For", request.remote_addr).split(",")[0].strip()
