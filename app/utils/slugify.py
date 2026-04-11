"""
app/utils/slugify.py — Generate URL-friendly slugs.
"""

import re
import uuid


def slugify(text):
    """Convert a string to a URL-safe slug."""
    text = text.lower().strip()
    text = re.sub(r"[^\w\s-]", "", text)
    text = re.sub(r"[\s_-]+", "-", text)
    text = re.sub(r"^-+|-+$", "", text)
    return text


def unique_slug(text, model, field="slug"):
    """Generate a slug that doesn't already exist in the DB."""
    base = slugify(text)
    slug = base
    # Append a short random suffix if slug is taken
    while model.query.filter(getattr(model, field) == slug).first():
        slug = f"{base}-{uuid.uuid4().hex[:6]}"
    return slug
