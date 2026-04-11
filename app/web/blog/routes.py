"""
app/web/blog/routes.py — Server-rendered Jinja2 blog (for teaching template rendering).

Routes:
  GET  /blog/              (post list)
  GET  /blog/<slug>        (post detail)
  GET  /blog/new           (create form)
  POST /blog/new           (save new post)
  GET  /blog/<id>/edit     (edit form)
  POST /blog/<id>/edit     (save edit)
  POST /blog/<id>/delete   (delete)
"""

from datetime import datetime
from flask import Blueprint, render_template, request, redirect, url_for, flash, session, abort

from app import db
from app.models.blog_post import BlogPost
from app.models.user import User
from app.utils.slugify import unique_slug

blog_web_bp = Blueprint("blog_web", __name__)


def _current_user():
    """Retrieve user from session (simple cookie-based auth for Jinja demo)."""
    user_id = session.get("user_id")
    return User.query.get(user_id) if user_id else None


@blog_web_bp.route("/")
def index():
    """Blog home — paginated published posts."""
    page  = request.args.get("page", 1, type=int)
    posts = BlogPost.query.filter_by(is_published=True)\
                .order_by(BlogPost.created_at.desc())\
                .paginate(page=page, per_page=6, error_out=False)
    return render_template("blog/index.html", posts=posts, user=_current_user())


@blog_web_bp.route("/<string:slug>")
def post_detail(slug):
    """Single post view."""
    post = BlogPost.query.filter_by(slug=slug, is_published=True).first_or_404()
    post.views += 1
    db.session.commit()
    return render_template("blog/detail.html", post=post, user=_current_user())


@blog_web_bp.route("/new", methods=["GET", "POST"])
def new_post():
    """Create a new blog post (form-based, Jinja demo)."""
    user = _current_user()
    if not user:
        flash("Please log in to create a post.", "warning")
        return redirect(url_for("auth.login"))

    if request.method == "POST":
        title   = request.form.get("title", "").strip()
        content = request.form.get("content", "").strip()
        tags_raw = request.form.get("tags", "")
        publish  = "publish" in request.form

        if not title or not content:
            flash("Title and content are required.", "danger")
            return render_template("blog/form.html", user=user, action="Create")

        post = BlogPost(
            author_id    = user.id,
            title        = title,
            slug         = unique_slug(title, BlogPost),
            content      = content,
            excerpt      = content[:200],
            tags         = [t.strip() for t in tags_raw.split(",") if t.strip()],
            is_published = publish,
            published_at = datetime.utcnow() if publish else None,
        )
        db.session.add(post)
        db.session.commit()
        flash("Post created!", "success")
        return redirect(url_for("blog_web.post_detail", slug=post.slug))

    return render_template("blog/form.html", user=user, action="Create", post=None)


@blog_web_bp.route("/<string:post_id>/edit", methods=["GET", "POST"])
def edit_post(post_id):
    """Edit an existing blog post."""
    user = _current_user()
    post = BlogPost.query.get_or_404(post_id)

    if not user or (post.author_id != user.id and not user.is_admin()):
        abort(403)

    if request.method == "POST":
        post.title   = request.form.get("title", post.title)
        post.content = request.form.get("content", post.content)
        post.excerpt = post.content[:200]
        tags_raw     = request.form.get("tags", "")
        post.tags    = [t.strip() for t in tags_raw.split(",") if t.strip()]
        publish      = "publish" in request.form
        if publish and not post.published_at:
            post.published_at = datetime.utcnow()
        post.is_published = publish
        db.session.commit()
        flash("Post updated!", "success")
        return redirect(url_for("blog_web.post_detail", slug=post.slug))

    return render_template("blog/form.html", user=user, action="Edit", post=post)


@blog_web_bp.route("/<string:post_id>/delete", methods=["POST"])
def delete_post(post_id):
    """Delete a blog post."""
    user = _current_user()
    post = BlogPost.query.get_or_404(post_id)

    if not user or (post.author_id != user.id and not user.is_admin()):
        abort(403)

    db.session.delete(post)
    db.session.commit()
    flash("Post deleted.", "info")
    return redirect(url_for("blog_web.index"))
