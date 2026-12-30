"""Produce for sale, and buyers looking for produce."""

import math
from datetime import timedelta

from flask import Blueprint, g, jsonify, request
from sqlalchemy.orm import joinedload

from extensions import db, limiter
from models import Listing
from rbac import login_required
from utils.timeutils import utcnow

bp = Blueprint("listings", __name__)

DEFAULT_RATE_LIMIT = "30 per minute"
KINDS = ("sell", "buy")
# Produce does not keep. A listing nobody renews stops showing instead of misleading buyers.
DAYS_OPEN = 30
MAX_NUMBER = 1_000_000_000
MAX_OPEN_PER_USER = 20


def _clean_text(data, field, limit, required=True):
    """Return (text, error). Text is None when an optional field is empty."""
    value = data.get(field)
    if value is None:
        value = ""
    if not isinstance(value, str):
        return None, f"{field} must be text"
    value = value.strip()
    if not value:
        return None, f"{field} is required" if required else None
    if len(value) > limit:
        return None, f"{field} must be {limit} characters or fewer"
    return value, None


def _clean_number(data, field, required=True):
    value = data.get(field)
    if value is None and not required:
        return None, None
    # bool is an int in Python, and JSON can carry NaN.
    if (
        isinstance(value, bool)
        or not isinstance(value, (int, float))
        or not math.isfinite(value)
        or not 0 < value <= MAX_NUMBER
    ):
        return None, f"{field} must be a number above zero"
    return value, None


def _clean_listing(data):
    """Return (fields, error) for the parts of a listing its owner writes."""
    fields = {}
    checks = (
        ("crop", _clean_text(data, "crop", 60)),
        ("quantity", _clean_number(data, "quantity")),
        ("unit", _clean_text(data, "unit", 40)),
        ("price", _clean_number(data, "price", required=False)),
        ("location", _clean_text(data, "location", 100)),
        ("notes", _clean_text(data, "notes", 500, required=False)),
        ("image_url", _clean_text(data, "image_url", 255, required=False)),
    )
    for name, (value, error) in checks:
        if error:
            return None, error
        fields[name] = value
    if fields["image_url"] and not fields["image_url"].startswith("https://"):
        return None, "image_url must be an https address"
    return fields, None


def _get_editable(listing_id):
    """Return (listing, error response). Owners and admins only."""
    listing = db.get_or_404(Listing, listing_id)
    if listing.user_id != g.current_user.id and not g.current_user.is_admin():
        return None, (jsonify({"error": "Forbidden"}), 403)
    return listing, None


@bp.get("")
@limiter.limit(DEFAULT_RATE_LIMIT)
def list_listings():
    """Open listings, newest first. `mine=1` returns all of the caller's own instead."""
    page = request.args.get("page", 1, type=int)
    per_page = min(request.args.get("per_page", 20, type=int), 50)
    kind = request.args.get("kind", "").strip()
    crop = request.args.get("crop", "").strip()
    location = request.args.get("location", "").strip()

    query = Listing.query.options(joinedload(Listing.owner))
    if request.args.get("mine") == "1":
        if g.current_user is None:
            return jsonify({"error": "Sign in to see your listings"}), 401
        query = query.filter_by(user_id=g.current_user.id)
    else:
        query = query.filter(Listing.closed_at.is_(None), Listing.expires_at > utcnow())
    if kind in KINDS:
        query = query.filter_by(kind=kind)
    if crop:
        query = query.filter(Listing.crop.icontains(crop, autoescape=True))
    if location:
        query = query.filter(Listing.location.icontains(location, autoescape=True))

    pagination = query.order_by(Listing.created_at.desc(), Listing.id.desc()).paginate(
        page=page, per_page=per_page, error_out=False
    )
    return jsonify(
        {
            "listings": [item.to_dict() for item in pagination.items],
            "total": pagination.total,
            "page": pagination.page,
            "pages": pagination.pages,
            "per_page": per_page,
        }
    )


@bp.post("")
@login_required
@limiter.limit(DEFAULT_RATE_LIMIT)
def create_listing():
    data = request.get_json() or {}
    kind = data.get("kind")
    if kind not in KINDS:
        return jsonify({"error": "kind must be sell or buy"}), 400
    fields, error = _clean_listing(data)
    if error:
        return jsonify({"error": error}), 400

    now = utcnow()
    open_now = Listing.query.filter(
        Listing.user_id == g.current_user.id,
        Listing.closed_at.is_(None),
        Listing.expires_at > now,
    ).count()
    if open_now >= MAX_OPEN_PER_USER:
        return jsonify(
            {"error": f"You already have {MAX_OPEN_PER_USER} open listings. Close one first"}
        ), 400

    listing = Listing(
        user_id=g.current_user.id,
        kind=kind,
        expires_at=now + timedelta(days=DAYS_OPEN),
        **fields,
    )
    db.session.add(listing)
    db.session.commit()
    return jsonify(listing.to_dict()), 201


@bp.put("/<int:listing_id>")
@login_required
@limiter.limit(DEFAULT_RATE_LIMIT)
def update_listing(listing_id):
    listing, refusal = _get_editable(listing_id)
    if refusal:
        return refusal
    fields, error = _clean_listing(request.get_json() or {})
    if error:
        return jsonify({"error": error}), 400
    for name, value in fields.items():
        setattr(listing, name, value)
    db.session.commit()
    return jsonify(listing.to_dict())


@bp.post("/<int:listing_id>/close")
@login_required
@limiter.limit(DEFAULT_RATE_LIMIT)
def close_listing(listing_id):
    listing, refusal = _get_editable(listing_id)
    if refusal:
        return refusal
    listing.closed_at = listing.closed_at or utcnow()
    db.session.commit()
    return jsonify(listing.to_dict())


@bp.post("/<int:listing_id>/reopen")
@login_required
@limiter.limit(DEFAULT_RATE_LIMIT)
def reopen_listing(listing_id):
    """Open again, or renew: either way it shows for another 30 days."""
    listing, refusal = _get_editable(listing_id)
    if refusal:
        return refusal
    listing.closed_at = None
    listing.expires_at = utcnow() + timedelta(days=DAYS_OPEN)
    db.session.commit()
    return jsonify(listing.to_dict())


@bp.delete("/<int:listing_id>")
@login_required
@limiter.limit(DEFAULT_RATE_LIMIT)
def delete_listing(listing_id):
    listing, refusal = _get_editable(listing_id)
    if refusal:
        return refusal
    db.session.delete(listing)
    db.session.commit()
    return jsonify({"message": "Listing deleted"})
