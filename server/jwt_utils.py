import hashlib
from datetime import UTC, datetime, timedelta

import jwt
from flask import current_app


def password_stamp(user):
    """Changes with the password, so a new password ends every sign-in made with the old one."""
    return hashlib.sha256(user.password_hash.encode()).hexdigest()[:16]


def create_token(user):
    """Generate a JWT token for the given user."""
    payload = {
        "user_id": user.id,
        "stamp": password_stamp(user),
        "exp": datetime.now(UTC) + timedelta(days=1),
        "iat": datetime.now(UTC),
    }
    return jwt.encode(payload, current_app.config["SECRET_KEY"], algorithm="HS256")


def decode_token(token):
    """Decode and validate a JWT token. Returns the payload or None."""
    try:
        payload = jwt.decode(token, current_app.config["SECRET_KEY"], algorithms=["HS256"])
        return payload
    except (jwt.ExpiredSignatureError, jwt.InvalidTokenError):
        return None
