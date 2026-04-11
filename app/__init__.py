"""
app/__init__.py — Application factory.
Creates and wires up the Flask app with all extensions and blueprints.
"""

import os
from flask import Flask
from flask_sqlalchemy import SQLAlchemy
from flask_migrate import Migrate
from flask_jwt_extended import JWTManager
from flask_bcrypt import Bcrypt
from flask_limiter import Limiter
from flask_limiter.util import get_remote_address
from flask_cors import CORS
from flask_caching import Cache
from flasgger import Swagger

from config import get_config

# ── Extension instances (no app bound yet) ────────
db = SQLAlchemy()
migrate = Migrate()
jwt = JWTManager()
bcrypt = Bcrypt()
limiter = Limiter(key_func=get_remote_address)
cors = CORS()
cache = Cache()


def create_app(config_class=None):
    """Factory function — creates a configured Flask application."""
    app = Flask(__name__, template_folder="templates", static_folder="static")

    # Load config
    cfg = config_class or get_config()
    app.config.from_object(cfg)

    # Ensure upload folder exists
    os.makedirs(app.config["UPLOAD_FOLDER"], exist_ok=True)

    # ── Bind extensions ───────────────────────────
    db.init_app(app)
    migrate.init_app(app, db)
    jwt.init_app(app)
    bcrypt.init_app(app)
    limiter.init_app(app)
    cors.init_app(app, resources={r"/api/*": {"origins": "*"}})
    cache.init_app(app)

    # ── Swagger / API docs ────────────────────────
    _init_swagger(app)

    # ── Register blueprints ───────────────────────
    _register_blueprints(app)

    # ── JWT error handlers ────────────────────────
    _register_jwt_handlers(app)

    # ── Shell context ─────────────────────────────
    @app.shell_context_processor
    def make_shell_context():
        from app.models import user, account, transaction  # noqa: F401
        return {"db": db}

    return app


def _init_swagger(app):
    swagger_config = {
        "headers": [],
        "specs": [{"endpoint": "apispec", "route": "/apispec.json", "rule_filter": lambda rule: True, "model_filter": lambda tag: True}],
        "static_url_path": "/flasgger_static",
        "swagger_ui": True,
        "specs_route": "/docs/",
    }
    template = {
        "swagger": "2.0",
        "info": {"title": "Payvance API", "description": "Payment Processor API — teaching edition", "version": "1.0.0"},
        "securityDefinitions": {
            "Bearer": {"type": "apiKey", "name": "Authorization", "in": "header", "description": "JWT: Bearer <token>"}
        },
    }
    Swagger(app, config=swagger_config, template=template)


def _register_blueprints(app):
    # API blueprints
    from app.api.auth.routes import auth_bp
    from app.api.users.routes import users_bp
    from app.api.admin.routes import admin_bp
    from app.api.accounts.routes import accounts_bp
    from app.api.transactions.routes import transactions_bp
    from app.api.transfers.routes import transfers_bp
    from app.api.airtime.routes import airtime_bp
    from app.api.bills.routes import bills_bp
    from app.api.cards.routes import cards_bp
    from app.api.loans.routes import loans_bp
    from app.api.payroll.routes import payroll_bp
    from app.api.beneficiaries.routes import beneficiaries_bp
    from app.api.blog_api.routes import blog_api_bp

    # Jinja / web blueprints
    from app.web.blog.routes import blog_web_bp

    api_prefix = "/api/v1"
    app.register_blueprint(auth_bp,          url_prefix=f"{api_prefix}/auth")
    app.register_blueprint(users_bp,         url_prefix=f"{api_prefix}/users")
    app.register_blueprint(admin_bp,         url_prefix=f"{api_prefix}/admin")
    app.register_blueprint(accounts_bp,      url_prefix=f"{api_prefix}/accounts")
    app.register_blueprint(transactions_bp,  url_prefix=f"{api_prefix}/transactions")
    app.register_blueprint(transfers_bp,     url_prefix=f"{api_prefix}/transfers")
    app.register_blueprint(airtime_bp,       url_prefix=f"{api_prefix}/airtime")
    app.register_blueprint(bills_bp,         url_prefix=f"{api_prefix}/bills")
    app.register_blueprint(cards_bp,         url_prefix=f"{api_prefix}/cards")
    app.register_blueprint(loans_bp,         url_prefix=f"{api_prefix}/loans")
    app.register_blueprint(payroll_bp,       url_prefix=f"{api_prefix}/payroll")
    app.register_blueprint(beneficiaries_bp, url_prefix=f"{api_prefix}/beneficiaries")
    app.register_blueprint(blog_api_bp,      url_prefix=f"{api_prefix}/blog")

    # Web (Jinja) blog
    app.register_blueprint(blog_web_bp,      url_prefix="/blog")


def _register_jwt_handlers(app):
    """Custom responses for JWT errors."""
    from flask import jsonify

    @jwt.unauthorized_loader
    def missing_token(reason):
        return jsonify({"error": "Missing token", "detail": reason}), 401

    @jwt.invalid_token_loader
    def invalid_token(reason):
        return jsonify({"error": "Invalid token", "detail": reason}), 422

    @jwt.expired_token_loader
    def expired_token(jwt_header, jwt_payload):
        return jsonify({"error": "Token expired"}), 401
