"""
config.py — Central application configuration.
Reads from environment variables (via .env) and exposes typed config classes.
"""

import os
from datetime import timedelta
from dotenv import load_dotenv

load_dotenv()


class BaseConfig:
    # ── Core ──────────────────────────────────────
    SECRET_KEY = os.getenv("SECRET_KEY", "dev-secret-key")
    DEBUG = False
    TESTING = False

    # ── Database ──────────────────────────────────
    SQLALCHEMY_DATABASE_URI = os.getenv("DATABASE_URL", "sqlite:///payvance.db")
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    SQLALCHEMY_ENGINE_OPTIONS = {"pool_pre_ping": True}

    # ── JWT ───────────────────────────────────────
    JWT_SECRET_KEY = os.getenv("JWT_SECRET_KEY", "jwt-dev-secret")
    JWT_ACCESS_TOKEN_EXPIRES = timedelta(hours=1)
    JWT_REFRESH_TOKEN_EXPIRES = timedelta(days=30)
    JWT_TOKEN_LOCATION = ["headers", "cookies"]
    JWT_COOKIE_SECURE = False  # set True in production (HTTPS)
    JWT_COOKIE_CSRF_PROTECT = True

    # ── Cache ─────────────────────────────────────
    # Toggle between "redis" and "simple" (in-memory) via CACHE_TYPE env var
    CACHE_TYPE = os.getenv("CACHE_TYPE", "simple")
    CACHE_DEFAULT_TIMEOUT = 300
    CACHE_REDIS_URL = os.getenv("REDIS_URL", "redis://localhost:6379/0")

    # ── Celery ────────────────────────────────────
    CELERY_BROKER_URL = os.getenv("CELERY_BROKER_URL", "redis://localhost:6379/1")
    CELERY_RESULT_BACKEND = os.getenv("CELERY_RESULT_BACKEND", "redis://localhost:6379/2")

    # ── Email ─────────────────────────────────────
    EMAIL_PROVIDER = os.getenv("EMAIL_PROVIDER", "smtp")  # "smtp" | "resend"
    EMAIL_FROM = os.getenv("EMAIL_FROM", "noreply@payvance.com")
    EMAIL_FROM_NAME = os.getenv("EMAIL_FROM_NAME", "Payvance")

    SMTP_HOST = os.getenv("SMTP_HOST", "smtp.gmail.com")
    SMTP_PORT = int(os.getenv("SMTP_PORT", 587))
    SMTP_USER = os.getenv("SMTP_USER", "")
    SMTP_PASSWORD = os.getenv("SMTP_PASSWORD", "")

    RESEND_API_KEY = os.getenv("RESEND_API_KEY", "")

    # ── File Uploads ──────────────────────────────
    UPLOAD_FOLDER = os.getenv("UPLOAD_FOLDER", "app/static/uploads")
    MAX_CONTENT_LENGTH = int(os.getenv("MAX_CONTENT_LENGTH", 5 * 1024 * 1024))  # 5MB
    ALLOWED_EXTENSIONS = {"png", "jpg", "jpeg", "gif", "webp"}

    # ── External APIs ─────────────────────────────
    EXCHANGERATE_API_KEY = os.getenv("EXCHANGERATE_API_KEY", "")
    EXCHANGERATE_BASE_URL = os.getenv("EXCHANGERATE_BASE_URL", "https://v6.exchangerate-api.com/v6")

    # ── AI ────────────────────────────────────────
    GROQ_API_KEY = os.getenv("GROQ_API_KEY", "")
    GROQ_MODEL = os.getenv("GROQ_MODEL", "llama3-8b-8192")

    # ── Business Rules ────────────────────────────
    BASE_CURRENCY = os.getenv("BASE_CURRENCY", "NGN")
    VAT_RATE = float(os.getenv("VAT_RATE", 0.075))          # 7.5%
    TRANSFER_FEE = float(os.getenv("TRANSFER_FEE", 50.0))
    AIRTIME_FEE_PERCENT = float(os.getenv("AIRTIME_FEE_PERCENT", 0.01))
    MAX_TRANSFER_DAILY = float(os.getenv("MAX_TRANSFER_DAILY", 5_000_000))
    PAGE_SIZE = int(os.getenv("PAGE_SIZE", 20))

    # ── 2FA ───────────────────────────────────────
    TOTP_ISSUER = os.getenv("TOTP_ISSUER", "Payvance")

    # ── Rate Limiting ─────────────────────────────
    RATELIMIT_STORAGE_URL = os.getenv("REDIS_URL", "memory://")
    RATELIMIT_DEFAULT = "200 per day;50 per hour"


class DevelopmentConfig(BaseConfig):
    DEBUG = True


class TestingConfig(BaseConfig):
    TESTING = True
    SQLALCHEMY_DATABASE_URI = "sqlite:///:memory:"
    JWT_COOKIE_CSRF_PROTECT = False


class ProductionConfig(BaseConfig):
    DEBUG = False
    JWT_COOKIE_SECURE = True
    JWT_COOKIE_CSRF_PROTECT = True


# Map env name → config class
config_map = {
    "development": DevelopmentConfig,
    "testing": TestingConfig,
    "production": ProductionConfig,
}


def get_config():
    env = os.getenv("FLASK_ENV", "development")
    return config_map.get(env, DevelopmentConfig)
