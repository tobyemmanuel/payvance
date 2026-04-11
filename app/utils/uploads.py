"""
app/utils/uploads.py — File upload handling helpers.
"""

import os
import uuid
from flask import current_app
from werkzeug.utils import secure_filename
from PIL import Image


ALLOWED_EXTENSIONS = {"png", "jpg", "jpeg", "gif", "webp"}


def allowed_file(filename):
    return "." in filename and filename.rsplit(".", 1)[1].lower() in ALLOWED_EXTENSIONS


def save_image(file, subfolder="avatars", max_size=(800, 800)):
    """
    Save an uploaded image file, resize it, and return the relative path.
    - file: werkzeug FileStorage object
    - subfolder: directory under UPLOAD_FOLDER
    - max_size: tuple (width, height) for thumbnail
    """
    if not file or not allowed_file(file.filename):
        raise ValueError("Invalid file type. Allowed: png, jpg, jpeg, gif, webp")

    upload_dir = os.path.join(current_app.config["UPLOAD_FOLDER"], subfolder)
    os.makedirs(upload_dir, exist_ok=True)

    ext = file.filename.rsplit(".", 1)[1].lower()
    filename = f"{uuid.uuid4().hex}.{ext}"
    filepath = os.path.join(upload_dir, filename)

    # Resize and save via Pillow
    img = Image.open(file)
    img.thumbnail(max_size, Image.LANCZOS)

    # Convert RGBA → RGB for JPEG compatibility
    if img.mode in ("RGBA", "P") and ext in ("jpg", "jpeg"):
        img = img.convert("RGB")

    img.save(filepath)

    # Return a web-accessible relative path
    return f"/static/uploads/{subfolder}/{filename}"


def delete_file(relative_path):
    """Remove a previously uploaded file from disk."""
    if not relative_path:
        return
    # Strip the leading /static to get the filesystem path
    rel = relative_path.lstrip("/static/")
    full_path = os.path.join(current_app.root_path, "static", rel)
    if os.path.exists(full_path):
        os.remove(full_path)
