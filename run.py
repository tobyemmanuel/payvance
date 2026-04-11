"""
run.py — Application entry point.

Development:
  python run.py

Production (gunicorn):
  gunicorn -w 4 -b 0.0.0.0:5000 "run:app"

Celery worker (separate terminal):
  celery -A run.celery worker --loglevel=info

Celery beat scheduler (separate terminal):
  celery -A run.celery beat --loglevel=info
"""

from app import create_app
from app.core.jobs.celery_app import make_celery

app    = create_app()
celery = make_celery(app)  # Expose celery for CLI commands

if __name__ == "__main__":
    app.run(
        host  = "0.0.0.0",
        port  = int(__import__("os").getenv("PORT", 5000)),
        debug = app.config.get("DEBUG", False),
    )
