"""
app/core/jobs/celery_app.py — Celery application factory.

Start worker:
  celery -A app.core.jobs.celery_app.celery worker --loglevel=info

Start beat (scheduler):
  celery -A app.core.jobs.celery_app.celery beat --loglevel=info
"""

from celery import Celery
from celery.schedules import crontab


def make_celery(app):
    """Bind Celery to the Flask app context so tasks can use db/config."""
    celery = Celery(
        app.import_name,
        broker=app.config["CELERY_BROKER_URL"],
        backend=app.config["CELERY_RESULT_BACKEND"],
    )
    celery.conf.update(app.config)

    # Push Flask app context into every task execution
    class ContextTask(celery.Task):
        def __call__(self, *args, **kwargs):
            with app.app_context():
                return self.run(*args, **kwargs)

    celery.Task = ContextTask
    return celery


# Shared Celery instance (configured later via make_celery in app factory)
celery = Celery(__name__)
