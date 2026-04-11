"""
scripts/seed.py — Database seeder.

Run with:
  python scripts/seed.py

Seeds:
  - 1 admin user
  - 3 regular users
  - Accounts for each user
  - Sample transactions
  - Default admin settings (VAT, fees, limits)
  - Sample blog posts
"""

import sys
import os
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from decimal import Decimal
from datetime import datetime, timedelta
from app import create_app, db, bcrypt
from app.models.user import User
from app.models.account import Account
from app.models.transaction import Transaction
from app.models.admin_setting import AdminSetting
from app.models.blog_post import BlogPost
from app.utils.security import generate_reference
from app.utils.slugify import unique_slug


def seed_admin_settings():
    """Seed default configurable settings."""
    defaults = [
        {"key": "vat_rate",              "value": "0.075",     "label": "VAT Rate",                "group": "tax"},
        {"key": "transfer_fee",          "value": "50.00",     "label": "Transfer Fee (₦)",         "group": "fees"},
        {"key": "airtime_fee_percent",   "value": "0.01",      "label": "Airtime Fee %",            "group": "fees"},
        {"key": "bill_flat_fee",         "value": "100.00",    "label": "Bill Payment Flat Fee (₦)","group": "fees"},
        {"key": "payroll_fee_per_item",  "value": "50.00",     "label": "Payroll Fee Per Employee (₦)", "group": "fees"},
        {"key": "max_transfer_daily",    "value": "5000000",   "label": "Max Daily Transfer (₦)",   "group": "limits"},
        {"key": "max_loan_amount",       "value": "5000000",   "label": "Max Loan Amount (₦)",      "group": "limits"},
        {"key": "min_loan_amount",       "value": "10000",     "label": "Min Loan Amount (₦)",      "group": "limits"},
        {"key": "loan_interest_rate",    "value": "5.0",       "label": "Loan Interest Rate (% pm)","group": "limits"},
        {"key": "card_daily_limit",      "value": "500000",    "label": "Card Daily Limit (₦)",     "group": "limits"},
        {"key": "maintenance_mode",      "value": "false",     "label": "Maintenance Mode",         "group": "general"},
        {"key": "support_email",         "value": "support@payvance.com", "label": "Support Email", "group": "general"},
    ]

    for d in defaults:
        if not AdminSetting.query.filter_by(key=d["key"]).first():
            db.session.add(AdminSetting(**d))
    db.session.commit()
    print(f"  ✓ {len(defaults)} admin settings seeded")


def seed_users():
    """Seed admin + 3 regular users with accounts."""
    users_data = [
        {
            "first_name": "Super",
            "last_name":  "Admin",
            "email":      "admin@payvance.com",
            "phone":      "08000000001",
            "password":   "Admin@123456",
            "role":       "admin",
            "is_verified": True,
        },
        {
            "first_name": "Amaka",
            "last_name":  "Okafor",
            "email":      "amaka@example.com",
            "phone":      "08012345678",
            "password":   "User@123456",
            "role":       "user",
            "is_verified": True,
        },
        {
            "first_name": "Emeka",
            "last_name":  "Nwosu",
            "email":      "emeka@example.com",
            "phone":      "08023456789",
            "password":   "User@123456",
            "role":       "user",
            "is_verified": True,
        },
        {
            "first_name": "Fatima",
            "last_name":  "Bello",
            "email":      "fatima@example.com",
            "phone":      "08034567890",
            "password":   "User@123456",
            "role":       "user",
            "is_verified": False,
        },
    ]

    created = []
    for ud in users_data:
        if User.query.filter_by(email=ud["email"]).first():
            print(f"  – Skipping {ud['email']} (already exists)")
            continue

        pw   = ud.pop("password")
        user = User(**ud, password_hash=bcrypt.generate_password_hash(pw).decode("utf-8"))
        # Set a default transaction PIN (1234) for demo users
        user.transaction_pin_hash = bcrypt.generate_password_hash("1234").decode("utf-8")
        db.session.add(user)
        db.session.flush()

        # Create savings account
        acct = Account(
            user_id      = user.id,
            account_name = user.full_name,
            account_type = "savings",
            balance      = Decimal("250000.00"),
            ledger_balance = Decimal("250000.00"),
        )
        db.session.add(acct)
        created.append((user, acct))

    db.session.commit()
    print(f"  ✓ {len(created)} users + accounts seeded")
    return created


def seed_transactions(user_account_pairs):
    """Seed sample transaction history."""
    count = 0
    for user, acct in user_account_pairs:
        samples = [
            {"type": "transfer_debit", "direction": "debit",  "amount": Decimal("15000"), "desc": "Rent payment"},
            {"type": "transfer_credit","direction": "credit", "amount": Decimal("50000"), "desc": "Salary credit"},
            {"type": "airtime",        "direction": "debit",  "amount": Decimal("1000"),  "desc": "MTN airtime — 08012345678"},
            {"type": "bill_electricity","direction":"debit",  "amount": Decimal("5000"),  "desc": "AEDC — 12345678901"},
            {"type": "bill_tv",        "direction": "debit",  "amount": Decimal("4900"),  "desc": "DSTV — 1234567890"},
        ]
        balance = acct.balance
        for i, s in enumerate(samples):
            ref = generate_reference("SEED")
            fee = Decimal("50") if s["direction"] == "debit" else Decimal("0")
            vat = (fee * Decimal("0.075")).quantize(Decimal("0.01"))
            total = s["amount"] + fee + vat

            bal_before = balance
            if s["direction"] == "debit":
                balance -= total
            else:
                balance += s["amount"]

            txn = Transaction(
                reference    = ref,
                account_id   = acct.id,
                type         = s["type"],
                amount       = s["amount"],
                fee          = fee,
                vat          = vat,
                total        = total if s["direction"] == "debit" else s["amount"],
                currency     = "NGN",
                direction    = s["direction"],
                balance_before = bal_before,
                balance_after  = balance,
                status       = "success",
                description  = s["desc"],
                created_at   = datetime.utcnow() - timedelta(days=30 - i * 5),
            )
            db.session.add(txn)
            count += 1

    db.session.commit()
    print(f"  ✓ {count} sample transactions seeded")


def seed_blog_posts(admin_user):
    """Seed a few blog posts for the Jinja demo."""
    posts_data = [
        {
            "title":   "Welcome to Payvance — Smart Banking for Everyone",
            "content": "Payvance is a modern digital banking platform designed to make financial services accessible to all Nigerians. From instant transfers to bill payments, we've got you covered.\n\nOur platform is built with security and convenience in mind. All transactions are encrypted and protected by industry-leading security standards.",
            "tags":    ["fintech", "banking", "welcome"],
            "publish": True,
        },
        {
            "title":   "5 Tips to Manage Your Finances Better",
            "content": "Managing money can be challenging, but with the right habits you can build financial security.\n\n1. Track every naira you spend\n2. Set a monthly budget and stick to it\n3. Save at least 20% of your income\n4. Avoid impulse purchases\n5. Use Payvance's AI analysis to understand your spending patterns.",
            "tags":    ["finance", "tips", "savings"],
            "publish": True,
        },
        {
            "title":   "Understanding 2-Factor Authentication",
            "content": "Two-factor authentication (2FA) adds an extra layer of security to your account. Even if someone has your password, they cannot access your account without the second factor.\n\nEnable 2FA on Payvance today via Settings → Security → Enable 2FA.",
            "tags":    ["security", "2fa", "tutorial"],
            "publish": True,
        },
    ]

    count = 0
    for p in posts_data:
        if BlogPost.query.filter_by(title=p["title"]).first():
            continue
        post = BlogPost(
            author_id    = admin_user.id,
            title        = p["title"],
            slug         = unique_slug(p["title"], BlogPost),
            content      = p["content"],
            excerpt      = p["content"][:200],
            tags         = p["tags"],
            is_published = p["publish"],
            published_at = datetime.utcnow() if p["publish"] else None,
        )
        db.session.add(post)
        count += 1

    db.session.commit()
    print(f"  ✓ {count} blog posts seeded")


def run():
    app = create_app()
    with app.app_context():
        print("\n🌱 Starting database seed...\n")
        db.create_all()

        seed_admin_settings()
        pairs = seed_users()

        # Get admin user for blog posts
        admin = User.query.filter_by(role="admin").first()
        regular_pairs = [(u, a) for u, a in pairs if u.role == "user"]

        if regular_pairs:
            seed_transactions(regular_pairs)

        if admin:
            seed_blog_posts(admin)

        print("\n✅ Seed complete!\n")
        print("  Admin login:   admin@payvance.com  /  Admin@123456")
        print("  User login:    amaka@example.com   /  User@123456")
        print("  Transaction PIN (demo users): 1234\n")


if __name__ == "__main__":
    run()
