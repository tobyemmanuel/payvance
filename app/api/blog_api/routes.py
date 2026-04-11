"""
app/api/blog_api/routes.py — RESTful Blog API (CRUD for posts).
Demonstrates full CRUD, query strings, headers, and file upload in one blueprint.
"""

from flask import Blueprint, request
from flask_jwt_extended import jwt_required, get_jwt_identity, verify_jwt_in_request

from app import db
from app.models.blog_post import BlogPost
from app.utils.responses import success, error, paginated
from app.utils.security import admin_required
from app.utils.pagination import paginate
from app.utils.slugify import unique_slug
from app.utils.uploads import save_image
from datetime import datetime

blog_api_bp = Blueprint("blog_api", __name__)


def _optional_auth():
    """Try JWT auth but don't fail if no token is present."""
    try:
        verify_jwt_in_request(optional=True)
        return get_jwt_identity()
    except Exception:
        return None


@blog_api_bp.route("/", methods=["GET"])
def list_posts():
    """List published blog posts (public). Admins can also see drafts.
    ---
    tags: [Blog API]
    parameters:
      - {in: query, name: tag, type: string}
      - {in: query, name: search, type: string}
    responses:
      200: {description: Paginated posts}
    """
    user_id  = _optional_auth()
    show_all = False

    if user_id:
        from app.models.user import User
        u = User.query.get(user_id)
        show_all = u and u.is_admin()

    q = BlogPost.query
    if not show_all:
        q = q.filter_by(is_published=True)

    tag    = request.args.get("tag")
    search = request.args.get("search")
    if tag:
        q = q.filter(BlogPost.tags.contains([tag]))
    if search:
        q = q.filter(BlogPost.title.ilike(f"%{search}%"))

    q = q.order_by(BlogPost.created_at.desc())
    items, total, page, page_size = paginate(q)
    data = [{
        "id": p.id, "title": p.title, "slug": p.slug,
        "excerpt": p.excerpt, "cover_image": p.cover_image,
        "author": p.author.full_name, "tags": p.tags,
        "views": p.views, "is_published": p.is_published,
        "published_at": p.published_at.isoformat() if p.published_at else None,
        "created_at": p.created_at.isoformat(),
    } for p in items]
    return paginated(data, total, page, page_size)


@blog_api_bp.route("/<string:slug>", methods=["GET"])
def get_post(slug):
    """Get a single blog post by slug.
    ---
    tags: [Blog API]
    parameters:
      - {in: path, name: slug, type: string}
    responses:
      200: {description: Post detail}
    """
    post = BlogPost.query.filter_by(slug=slug, is_published=True).first()
    if not post:
        return error("Post not found", 404)

    # Increment view count
    post.views += 1
    db.session.commit()

    return success({
        "id": post.id, "title": post.title, "slug": post.slug,
        "content": post.content, "excerpt": post.excerpt,
        "cover_image": post.cover_image, "author": post.author.full_name,
        "tags": post.tags, "views": post.views,
        "published_at": post.published_at.isoformat() if post.published_at else None,
    })


@blog_api_bp.route("/", methods=["POST"])
@jwt_required()
def create_post():
    """Create a new blog post (authenticated users).
    ---
    tags: [Blog API]
    security: [{Bearer: []}]
    consumes: [multipart/form-data]
    parameters:
      - {in: formData, name: title,   type: string, required: true}
      - {in: formData, name: content, type: string, required: true}
      - {in: formData, name: excerpt, type: string}
      - {in: formData, name: tags,    type: string, description: comma-separated}
      - {in: formData, name: cover,   type: file}
      - {in: formData, name: publish, type: boolean}
    responses:
      201: {description: Post created}
    """
    user_id = get_jwt_identity()
    title   = request.form.get("title", "").strip()
    content = request.form.get("content", "").strip()

    if not title or not content:
        return error("title and content are required", 400)

    tags_raw  = request.form.get("tags", "")
    tags      = [t.strip() for t in tags_raw.split(",") if t.strip()] if tags_raw else []
    publish   = request.form.get("publish", "false").lower() == "true"

    cover_url = None
    if "cover" in request.files:
        try:
            cover_url = save_image(request.files["cover"], subfolder="blog")
        except ValueError as e:
            return error(str(e), 400)

    post = BlogPost(
        author_id    = user_id,
        title        = title,
        slug         = unique_slug(title, BlogPost),
        content      = content,
        excerpt      = request.form.get("excerpt") or content[:200],
        cover_image  = cover_url,
        tags         = tags,
        is_published = publish,
        published_at = datetime.utcnow() if publish else None,
    )
    db.session.add(post)
    db.session.commit()
    return success({"id": post.id, "slug": post.slug}, "Post created", 201)


@blog_api_bp.route("/<string:post_id>", methods=["PUT"])
@jwt_required()
def update_post(post_id):
    """Update a blog post (author or admin only).
    ---
    tags: [Blog API]
    security: [{Bearer: []}]
    responses:
      200: {description: Post updated}
    """
    user_id = get_jwt_identity()
    post    = BlogPost.query.get(post_id)
    if not post:
        return error("Post not found", 404)

    from app.models.user import User
    user = User.query.get(user_id)
    if post.author_id != user_id and not user.is_admin():
        return error("Forbidden", 403)

    data = request.get_json() or {}
    if "title"   in data: post.title   = data["title"]
    if "content" in data: post.content = data["content"]
    if "excerpt" in data: post.excerpt = data["excerpt"]
    if "tags"    in data: post.tags    = data["tags"]
    if "is_published" in data:
        post.is_published = data["is_published"]
        if data["is_published"] and not post.published_at:
            post.published_at = datetime.utcnow()

    db.session.commit()
    return success({"id": post.id, "slug": post.slug}, "Post updated")


@blog_api_bp.route("/<string:post_id>", methods=["DELETE"])
@jwt_required()
def delete_post(post_id):
    """Delete a blog post (author or admin).
    ---
    tags: [Blog API]
    security: [{Bearer: []}]
    responses:
      200: {description: Post deleted}
    """
    user_id = get_jwt_identity()
    post    = BlogPost.query.get(post_id)
    if not post:
        return error("Post not found", 404)

    from app.models.user import User
    user = User.query.get(user_id)
    if post.author_id != user_id and not user.is_admin():
        return error("Forbidden", 403)

    db.session.delete(post)
    db.session.commit()
    return success(message="Post deleted")
