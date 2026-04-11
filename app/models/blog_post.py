"""
app/models/blog_post.py — Blog post model for Jinja2 template demo.
"""

import uuid
from datetime import datetime
from app import db


class BlogPost(db.Model):
    __tablename__ = "blog_posts"

    id         = db.Column(db.String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    author_id  = db.Column(db.String(36), db.ForeignKey("users.id"), nullable=False)
    title      = db.Column(db.String(500), nullable=False)
    slug       = db.Column(db.String(600), unique=True, nullable=False, index=True)
    content    = db.Column(db.Text, nullable=False)
    excerpt    = db.Column(db.Text, nullable=True)
    cover_image = db.Column(db.String(500), nullable=True)
    is_published = db.Column(db.Boolean, default=False)
    views      = db.Column(db.Integer, default=0)
    tags       = db.Column(db.JSON, nullable=True)  # list of strings

    published_at = db.Column(db.DateTime, nullable=True)
    created_at   = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at   = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    author = db.relationship("User", back_populates="blog_posts")

    def __repr__(self):
        return f"<BlogPost '{self.title[:40]}'>"
