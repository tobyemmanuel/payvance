"""
app/utils/pagination.py — Query pagination helper.
"""

from flask import request, current_app


def paginate(query):
    """
    Apply page/page_size query params to a SQLAlchemy query.
    Returns (items, total, page, page_size).
    """
    page      = max(1, request.args.get("page", 1, type=int))
    page_size = min(
        request.args.get("page_size", current_app.config.get("PAGE_SIZE", 20), type=int),
        100,   # hard cap — never return more than 100 per request
    )

    total      = query.count()
    items      = query.offset((page - 1) * page_size).limit(page_size).all()

    return items, total, page, page_size
