"""
app/utils/responses.py — Standardised JSON response helpers.
"""

from flask import jsonify


def success(data=None, message="Success", status_code=200, meta=None):
    """Return a consistent success envelope."""
    payload = {"success": True, "message": message}
    if data is not None:
        payload["data"] = data
    if meta:
        payload["meta"] = meta
    return jsonify(payload), status_code


def error(message="An error occurred", status_code=400, errors=None):
    """Return a consistent error envelope."""
    payload = {"success": False, "message": message}
    if errors:
        payload["errors"] = errors
    return jsonify(payload), status_code


def paginated(items, total, page, page_size, message="Success"):
    """Return paginated results with metadata."""
    return success(
        data=items,
        message=message,
        meta={
            "total": total,
            "page": page,
            "page_size": page_size,
            "pages": (total + page_size - 1) // page_size,
        },
    )
