# ── Payvance Makefile ─────────────────────────────────────────────────────────
# Usage: make <target>

.PHONY: install run seed migrate shell test worker beat lint clean

# Install Python dependencies
install:
	pip install -r requirements.txt

# Run the Flask development server
run:
	python run.py

# Initialise the database and run migrations
db-init:
	flask db init

db-migrate:
	flask db migrate -m "$(msg)"

db-upgrade:
	flask db upgrade

db-downgrade:
	flask db downgrade

# Seed the database with sample data
seed:
	python scripts/seed.py

# Flask shell
shell:
	flask shell

# Run all tests
test:
	pytest tests/ -v --tb=short

# Celery background worker
worker:
	celery -A run.celery worker --loglevel=info

# Celery beat (scheduled tasks)
beat:
	celery -A run.celery beat --loglevel=info

# Lint with flake8 (install separately: pip install flake8)
lint:
	flake8 app/ --max-line-length=120 --ignore=E501,W503

# Remove .pyc and __pycache__ files
clean:
	find . -type f -name "*.pyc" -delete
	find . -type d -name "__pycache__" -exec rm -rf {} + 2>/dev/null || true

# Full setup from scratch
setup: install db-upgrade seed
	@echo "\n✅ Payvance is ready! Run 'make run' to start."
