# Payvance — Payment Processor API

> A full-featured, production-style Python/Flask payment API built for **teaching purposes**.  
> Covers authentication, RBAC, database migrations, caching, background jobs, email, AI integration, and much more.

---

## Table of Contents

- [Features](#features)
- [Tech Stack](#tech-stack)
- [Project Structure](#project-structure)
- [Quick Start](#quick-start)
- [Environment Variables](#environment-variables)
- [API Documentation](#api-documentation)
- [Running Background Workers](#running-background-workers)
- [Seeded Accounts](#seeded-accounts)
- [Key Teaching Concepts](#key-teaching-concepts)

---

## Features

### Auth & Security
- JWT Authentication (access + refresh tokens)
- Role-Based Access Control: `admin` and `user`
- Two-Factor Authentication (TOTP / Google Authenticator)
- Transaction PIN (hashed, separate from password)
- Password reset via email token
- Email verification
- Rate limiting on auth endpoints
- IP address logging on transactions

### Payment Features (all mocked)
| Feature | Endpoint |
|---|---|
| Account creation & lookup | `POST /accounts`, `GET /accounts/lookup` |
| Balance | `GET /accounts/<id>/balance` |
| Bank Transfer | `POST /transfers/` |
| Airtime | `POST /airtime/` |
| Bill Payments (electricity, TV, internet…) | `POST /bills/pay` |
| Recurring Bills | `POST /bills/recurring` |
| Virtual Cards | `POST /cards/` |
| Loans (apply, approve, disburse, repay) | `POST /loans/` |
| Payroll (batch transfers) | `POST /payroll/` |
| Beneficiaries (saved recipients) | `CRUD /beneficiaries/` |
| Statement download (CSV) | `GET /accounts/<id>/statement` |
| Receipt download (PDF) | `GET /transactions/<id>/receipt` |

### Admin Features
- Suspend / unsuspend users
- Delete users
- View all transactions (filterable by user, date, type)
- Admin top-up (credit any account)
- Manage system settings (VAT, fees, limits) via API
- Approve / reject / disburse loans
- Dashboard statistics

### Email Service
- Toggle between **SMTP** and **Resend** via `EMAIL_PROVIDER` env var
- Jinja2 HTML email templates for: welcome, verification, password reset, transaction alert, OTP, loan status, account suspension

### Caching
- Toggle between **Redis** and **in-memory** via `CACHE_TYPE` env var
- Account lookups, exchange rates, and session data are cached

### Background Jobs (Celery)
- Send emails asynchronously
- Process recurring bill payments (hourly)
- Clean expired password reset tokens (daily)
- Flag overdue loans (daily)

### AI Integration (Groq — Free)
- `POST /transactions/analyse` — AI spending analysis using **Llama 3** via [Groq](https://console.groq.com) free tier

### External API
- Live exchange rates via [ExchangeRate-API](https://www.exchangerate-api.com) (free tier)

### Jinja2 Blog (teaching demo)
- Full CRUD blog at `/blog/`
- Demonstrates: template inheritance, loops, conditionals, filters, flash messages, forms, pagination

---

## 🛠 Tech Stack

| Layer | Library |
|---|---|
| Web Framework | Flask 3.0 |
| ORM | SQLAlchemy + Flask-Migrate (Alembic) |
| Database | PostgreSQL |
| Auth | Flask-JWT-Extended |
| Password Hashing | Flask-Bcrypt |
| Validation | Marshmallow |
| Cache | Flask-Caching (Redis or in-memory) |
| Background Jobs | Celery + Redis |
| Email | smtplib (SMTP) or Resend SDK |
| AI | Groq (free — Llama 3) |
| PDF | ReportLab |
| Image Processing | Pillow |
| API Docs | Flasgger (Swagger UI) |
| Rate Limiting | Flask-Limiter |
| CORS | Flask-CORS |
| 2FA | pyotp + qrcode |

---

## Project Structure

```
payvance/
├── run.py                      # App entry point
├── config.py                   # Config classes (dev / test / prod)
├── requirements.txt
├── Makefile
├── .env.example
│
├── app/
│   ├── __init__.py             # Application factory
│   │
│   ├── api/                    # API blueprints
│   │   ├── auth/               # Register, login, 2FA, password reset
│   │   ├── users/              # Profile, avatar, PIN, password change
│   │   ├── admin/              # User management, settings, loans, dashboard
│   │   ├── accounts/           # Account CRUD, balance, lookup, statement
│   │   ├── transactions/       # History, receipts, AI analysis
│   │   ├── transfers/          # Bank transfers
│   │   ├── airtime/            # Airtime purchase
│   │   ├── bills/              # Bill payments + recurring bills
│   │   ├── cards/              # Virtual card management
│   │   ├── loans/              # Loan application + repayment
│   │   ├── payroll/            # Batch payroll disbursement
│   │   ├── beneficiaries/      # Saved recipients CRUD
│   │   └── blog_api/           # REST blog API
│   │
│   ├── web/
│   │   └── blog/               # Jinja2-rendered blog (teaching)
│   │
│   ├── models/                 # SQLAlchemy models
│   │   ├── user.py
│   │   ├── account.py
│   │   ├── transaction.py
│   │   ├── beneficiary.py
│   │   ├── card.py
│   │   ├── loan.py
│   │   ├── bill.py
│   │   ├── payroll.py
│   │   ├── admin_setting.py
│   │   └── blog_post.py
│   │
│   ├── schemas/                # Marshmallow validation schemas
│   │   ├── user_schema.py
│   │   └── transaction_schema.py
│   │
│   ├── core/
│   │   ├── email/              # Email service (SMTP / Resend toggle)
│   │   ├── cache/              # Cache helpers
│   │   └── jobs/               # Celery tasks + beat schedule
│   │
│   ├── services/
│   │   ├── ai/                 # Groq AI integration
│   │   ├── external/           # Exchange rate API
│   │   └── billing_service.py  # Reusable billing logic
│   │
│   ├── utils/
│   │   ├── responses.py        # Standardised JSON responses
│   │   ├── security.py         # RBAC decorators, token helpers
│   │   ├── pagination.py       # Query paginator
│   │   ├── uploads.py          # File upload + image resize
│   │   └── slugify.py          # URL slug generator
│   │
│   ├── templates/
│   │   ├── email/              # HTML email templates
│   │   └── blog/               # Jinja2 blog templates
│   │
│   └── static/
│       └── uploads/            # User-uploaded files
│
├── scripts/
│   └── seed.py                 # Database seeder
│
└── tests/
    └── test_auth.py            # pytest test suite
```

---

## Quick Start

### 1. Clone and install dependencies

```bash
git clone <repo-url>
cd payvance
python -m venv venv
source venv/bin/activate      # Windows: venv\Scripts\activate
pip install -r requirements.txt
```

### 2. Configure environment variables

```bash
cp .env.example .env
# Open .env and fill in your DATABASE_URL, email settings, Groq API key, etc.
```

### 3. Initialise the database

```bash
flask db init                        # creates the migrations/ folder (run once)
flask db migrate -m "Initial migration"   # generates the migration script
flask db upgrade                     # applies migrations to the database
```

### 4. Seed sample data

```bash
python scripts/seed.py
```

### 5. Start the development server

```bash
python run.py
```

Or equivalently:
```bash
flask run
```

Your app is now running:
- **API base:** http://localhost:5000/api/v1/
- **Swagger docs:** http://localhost:5000/docs/
- **Jinja2 blog:** http://localhost:5000/blog/

### 6. (Optional) Start background workers

Open two additional terminals for async tasks and scheduled jobs:

```bash
# Terminal 2 — processes background tasks (emails, alerts)
celery -A run.celery worker --loglevel=info

# Terminal 3 — runs scheduled tasks (recurring bills, cleanup)
celery -A run.celery beat --loglevel=info
```

> **Note:** Workers require Redis. If you just want to explore the API without background jobs, you can skip this step.

### 7. Run the test suite

```bash
pytest tests/ -v
```

---

## Environment Variables

| Variable | Description | Default |
|---|---|---|
| `FLASK_ENV` | `development` / `production` | `development` |
| `DATABASE_URL` | PostgreSQL connection string | — |
| `SECRET_KEY` | Flask secret key | — |
| `JWT_SECRET_KEY` | JWT signing key | — |
| `CACHE_TYPE` | `redis` or `simple` (in-memory) | `simple` |
| `REDIS_URL` | Redis connection string | `redis://localhost:6379/0` |
| `EMAIL_PROVIDER` | `smtp` or `resend` | `smtp` |
| `SMTP_HOST` | SMTP server hostname | `smtp.gmail.com` |
| `SMTP_PORT` | SMTP port | `587` |
| `SMTP_USER` | SMTP username/email | — |
| `SMTP_PASSWORD` | SMTP password / app password | — |
| `RESEND_API_KEY` | Resend API key (if using Resend) | — |
| `GROQ_API_KEY` | Groq AI API key (free) | — |
| `EXCHANGERATE_API_KEY` | ExchangeRate-API key (free) | — |
| `VAT_RATE` | Default VAT rate | `0.075` (7.5%) |
| `TRANSFER_FEE` | Default transfer fee (₦) | `50.00` |

---

## API Documentation

Interactive Swagger UI is available at:

```
http://localhost:5000/docs/
```

All endpoints are documented with request/response schemas.

### Key Endpoints

```
POST   /api/v1/auth/register
POST   /api/v1/auth/login
POST   /api/v1/auth/refresh
GET    /api/v1/auth/verify-email/<token>
POST   /api/v1/auth/forgot-password
POST   /api/v1/auth/reset-password
POST   /api/v1/auth/2fa/setup
POST   /api/v1/auth/2fa/verify

GET    /api/v1/users/me
PUT    /api/v1/users/me
POST   /api/v1/users/me/avatar
POST   /api/v1/users/me/change-password
POST   /api/v1/users/me/set-pin

GET    /api/v1/accounts/lookup?account_number=&bank=
GET    /api/v1/accounts/<id>/balance
GET    /api/v1/accounts/<id>/statement

GET    /api/v1/transactions/
POST   /api/v1/transactions/analyse        ← AI analysis
GET    /api/v1/transactions/<id>/receipt   ← PDF download

POST   /api/v1/transfers/
GET    /api/v1/transfers/banks

POST   /api/v1/airtime/
POST   /api/v1/bills/pay
POST   /api/v1/bills/recurring

POST   /api/v1/cards/
POST   /api/v1/cards/<id>/freeze

POST   /api/v1/loans/
POST   /api/v1/loans/<id>/repay

POST   /api/v1/payroll/

CRUD   /api/v1/beneficiaries/

CRUD   /api/v1/blog/                      ← REST blog API
CRUD   /blog/                             ← Jinja2-rendered blog

GET    /api/v1/admin/dashboard
GET    /api/v1/admin/users
POST   /api/v1/admin/users/<id>/suspend
POST   /api/v1/admin/users/<id>/unsuspend
GET    /api/v1/admin/transactions
POST   /api/v1/admin/topup
CRUD   /api/v1/admin/settings
GET    /api/v1/admin/loans
PUT    /api/v1/admin/loans/<id>
```

---

## Running Background Workers

Celery requires Redis running locally. Start each in a separate terminal:

```bash
# Terminal 2 — Celery worker (processes async tasks like emails)
celery -A run.celery worker --loglevel=info

# Terminal 3 — Celery beat (runs scheduled tasks like recurring bills)
celery -A run.celery beat --loglevel=info
```

---

## Seeded Accounts

After running `python scripts/seed.py`:

| Role | Email | Password | PIN |
|---|---|---|---|
| Admin | admin@payvance.com | Admin@123456 | 1234 |
| User | amaka@example.com | User@123456 | 1234 |
| User | emeka@example.com | User@123456 | 1234 |

---

## Key Teaching Concepts

| Concept | Where to find it |
|---|---|
| Application Factory | `app/__init__.py` |
| Blueprints | Every `app/api/*/routes.py` |
| SQLAlchemy Models + Relationships | `app/models/` |
| Marshmallow Validation | `app/schemas/` |
| JWT Auth + RBAC | `app/utils/security.py`, `auth/routes.py` |
| 2FA (TOTP) | `app/api/auth/routes.py` |
| Caching (Redis / in-memory toggle) | `app/core/cache/`, `.env` `CACHE_TYPE` |
| Email (SMTP / Resend toggle) | `app/core/email/`, `.env` `EMAIL_PROVIDER` |
| Background Jobs (Celery) | `app/core/jobs/` |
| File Upload + Pillow resize | `app/utils/uploads.py`, `users/routes.py` |
| PDF Generation (ReportLab) | `app/api/transactions/routes.py` |
| External API call | `app/services/external/exchange_rate.py` |
| AI Integration (Groq/Llama3) | `app/services/ai/groq_service.py` |
| Query params, headers, cookies, body | `accounts/routes.py`, `beneficiaries/routes.py` |
| Jinja2 templates | `app/templates/blog/`, `app/web/blog/routes.py` |
| Pagination | `app/utils/pagination.py` |
| Standardised API responses | `app/utils/responses.py` |
| Database Seeding | `scripts/seed.py` |
| Pytest testing | `tests/test_auth.py` |

---

## Free API Keys

| Service | Link | Usage |
|---|---|---|
| **Groq AI** (Llama 3) | https://console.groq.com | Transaction analysis |
| **ExchangeRate-API** | https://www.exchangerate-api.com | Currency conversion |
| **Resend** | https://resend.com | Transactional email |

---

## License

MIT — free for educational use.
