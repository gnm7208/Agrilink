import secrets
from datetime import timedelta

from werkzeug.security import check_password_hash, generate_password_hash

from extensions import db
from utils.timeutils import utcnow


class Role(db.Model):
    __tablename__ = "roles"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(50), unique=True, nullable=False)

    @classmethod
    def get_by_name(cls, name: str) -> "Role | None":
        return cls.query.filter_by(name=name).first()

    def __repr__(self) -> str:
        return f"<Role {self.name}>"

    def to_dict(self):
        return {
            "id": self.id,
            "name": self.name,
        }


class User(db.Model):
    __tablename__ = "users"

    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    password_hash = db.Column(db.String(255), nullable=False)
    # NOTE: Kept for backward compatibility with existing code/rows.
    # New code should prefer Role via role_id/role_obj.
    role = db.Column(db.String(20), nullable=False)  # farmer | expert | admin
    role_id = db.Column(db.Integer, db.ForeignKey("roles.id"), nullable=True)
    bio = db.Column(db.Text)
    location = db.Column(db.String(100))
    profile_image_url = db.Column(db.String(255))
    email_verified = db.Column(db.Boolean, default=False, nullable=False)
    email_verification_token = db.Column(db.String(255), nullable=True, index=True)
    email_verification_expires = db.Column(db.DateTime, nullable=True)
    # Moderation state set by admins: active | suspended | banned.
    status = db.Column(db.String(20), nullable=False, default="active", server_default="active")
    created_at = db.Column(db.DateTime, default=utcnow)
    updated_at = db.Column(db.DateTime, onupdate=utcnow)

    role_obj = db.relationship("Role", backref="users")

    def set_role_by_name(self, role_name: str) -> None:
        """
        Assign a Role by name.

        Used during registration to default new users to the 'user' role,
        without hard-coding role IDs.
        """
        role = Role.get_by_name(role_name)
        if role is None:
            raise ValueError(f"Role '{role_name}' does not exist")
        self.role_obj = role
        self.role_id = role.id
        # Keep legacy column in sync for existing code paths.
        self.role = role_name

    posts = db.relationship("Post", backref="author", lazy=True)
    sent_messages = db.relationship("Message", foreign_keys="Message.sender_id", backref="sender")
    received_messages = db.relationship(
        "Message", foreign_keys="Message.receiver_id", backref="receiver"
    )

    def is_admin(self) -> bool:
        """Return True if the user's assigned role is 'admin'."""
        if self.role_obj is not None:
            return self.role_obj.name == "admin"
        # Fallback for legacy rows/code paths prior to role_id backfill.
        return self.role == "admin"

    def is_active_status(self) -> bool:
        """Return True unless an admin has suspended or banned this account."""
        return self.status == "active"

    def set_password(self, password: str) -> None:
        """Hash password using Werkzeug for secure storage."""
        self.password_hash = generate_password_hash(password)

    def check_password(self, password: str) -> bool:
        """Verify password against stored hash."""
        return check_password_hash(self.password_hash, password)

    def to_dict(self, include_email=False, include_stats=False) -> dict:
        data = {
            "id": self.id,
            "username": self.username,
            "bio": self.bio,
            "location": self.location,
            "profile_image_url": self.profile_image_url,
            "role": self.role,
            "email_verified": self.email_verified,
            "status": self.status,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }
        if include_email:
            data["email"] = self.email
        if include_stats:
            from models import Follow, Post

            data["posts_count"] = Post.query.filter_by(author_id=self.id).count()
            data["followers_count"] = Follow.query.filter_by(followed_id=self.id).count()
            data["following_count"] = Follow.query.filter_by(follower_id=self.id).count()
        return data

    def __repr__(self):
        return f"<User {self.username}>"


class Community(db.Model):
    __tablename__ = "communities"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(120), nullable=False)
    description = db.Column(db.Text)
    image_url = db.Column(db.String(255))
    created_by = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    # Reserved for admin soft-hide; community deletes are hard deletes today.
    is_active = db.Column(db.Boolean, nullable=False, default=True, server_default="true")
    created_at = db.Column(db.DateTime, default=utcnow)

    members = db.relationship(
        "CommunityMembership", backref="community", cascade="all, delete-orphan"
    )
    posts = db.relationship("Post", backref="community", lazy=True)
    messages = db.relationship("Message", backref="community", lazy=True)

    def to_dict(self):
        return {
            "id": self.id,
            "name": self.name,
            "description": self.description,
            "image_url": self.image_url,
            "created_by": self.created_by,
            "is_active": self.is_active,
            "member_count": len(self.members),
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }

    def __repr__(self):
        return f"<Community {self.name}>"


class CommunityMembership(db.Model):
    __tablename__ = "community_memberships"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    community_id = db.Column(db.Integer, db.ForeignKey("communities.id"), nullable=False)
    created_at = db.Column(db.DateTime, default=utcnow)

    user = db.relationship("User", backref="community_memberships")

    def to_dict(self):
        return {
            "id": self.id,
            "user_id": self.user_id,
            "community_id": self.community_id,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }


class Post(db.Model):
    __tablename__ = "posts"

    id = db.Column(db.Integer, primary_key=True)
    author_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    community_id = db.Column(db.Integer, db.ForeignKey("communities.id"))
    title = db.Column(db.String(255))
    content = db.Column(db.Text, nullable=False)
    created_at = db.Column(db.DateTime, default=utcnow)
    updated_at = db.Column(db.DateTime, onupdate=utcnow)

    images = db.relationship("PostImage", backref="post", cascade="all, delete-orphan")
    likes = db.relationship("Like", backref="post", cascade="all, delete-orphan")
    comments = db.relationship("Comment", backref="post", cascade="all, delete-orphan")

    def to_dict(self, include_relations=True):
        data = {
            "id": self.id,
            "author_id": self.author_id,
            "community_id": self.community_id,
            "title": self.title,
            "content": self.content,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
        }
        if include_relations:
            data["images"] = [img.to_dict() for img in self.images]
            data["likes_count"] = len(self.likes)
            data["comments_count"] = len(self.comments)
        return data

    def __repr__(self):
        return f"<Post {self.id}>"


class PostImage(db.Model):
    __tablename__ = "post_images"

    id = db.Column(db.Integer, primary_key=True)
    post_id = db.Column(db.Integer, db.ForeignKey("posts.id"), nullable=False)
    image_url = db.Column(db.String(255), nullable=False)
    created_at = db.Column(db.DateTime, default=utcnow)

    def to_dict(self):
        return {
            "id": self.id,
            "post_id": self.post_id,
            "image_url": self.image_url,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }


class Like(db.Model):
    __tablename__ = "likes"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    post_id = db.Column(db.Integer, db.ForeignKey("posts.id"), nullable=False)
    created_at = db.Column(db.DateTime, default=utcnow)

    user = db.relationship("User", backref="likes")

    __table_args__ = (db.UniqueConstraint("user_id", "post_id", name="unique_user_post_like"),)

    def to_dict(self):
        return {
            "id": self.id,
            "user_id": self.user_id,
            "post_id": self.post_id,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }


class Comment(db.Model):
    __tablename__ = "comments"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    post_id = db.Column(db.Integer, db.ForeignKey("posts.id"), nullable=False)
    content = db.Column(db.Text, nullable=False)
    created_at = db.Column(db.DateTime, default=utcnow)

    user = db.relationship("User", backref="comments")

    def to_dict(self):
        return {
            "id": self.id,
            "user_id": self.user_id,
            "post_id": self.post_id,
            "content": self.content,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }


class Follow(db.Model):
    __tablename__ = "follows"

    id = db.Column(db.Integer, primary_key=True)
    follower_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    followed_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    created_at = db.Column(db.DateTime, default=utcnow)

    follower = db.relationship("User", foreign_keys=[follower_id])
    followed = db.relationship("User", foreign_keys=[followed_id])

    __table_args__ = (db.UniqueConstraint("follower_id", "followed_id", name="unique_follow"),)

    def to_dict(self):
        return {
            "id": self.id,
            "follower_id": self.follower_id,
            "followed_id": self.followed_id,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }


class Message(db.Model):
    __tablename__ = "messages"

    id = db.Column(db.Integer, primary_key=True)
    sender_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    receiver_id = db.Column(db.Integer, db.ForeignKey("users.id"))
    community_id = db.Column(db.Integer, db.ForeignKey("communities.id"))
    content = db.Column(db.Text, nullable=False)
    created_at = db.Column(db.DateTime, default=utcnow)
    read_at = db.Column(db.DateTime, nullable=True)

    def to_dict(self):
        return {
            "id": self.id,
            "sender_id": self.sender_id,
            "receiver_id": self.receiver_id,
            "community_id": self.community_id,
            "content": self.content,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "read_at": self.read_at.isoformat() if self.read_at else None,
        }


class PasswordResetToken(db.Model):
    """Store password reset tokens with expiration."""

    __tablename__ = "password_reset_tokens"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    token = db.Column(db.String(100), unique=True, nullable=False)
    created_at = db.Column(db.DateTime, default=utcnow)
    expires_at = db.Column(db.DateTime, nullable=False)
    used = db.Column(db.Boolean, default=False)

    user = db.relationship("User", backref="reset_tokens")

    # Token valid for 1 hour
    TOKEN_EXPIRY_HOURS = 1

    @classmethod
    def create_token(cls, user_id: int) -> "PasswordResetToken":
        """Generate a new password reset token for a user."""
        # Invalidate any existing unused tokens for this user
        cls.query.filter_by(user_id=user_id, used=False).update({"used": True})

        token = secrets.token_urlsafe(32)
        expires_at = utcnow() + timedelta(hours=cls.TOKEN_EXPIRY_HOURS)

        reset_token = cls(user_id=user_id, token=token, expires_at=expires_at)
        db.session.add(reset_token)
        db.session.commit()
        return reset_token

    @classmethod
    def get_valid_token(cls, token: str) -> "PasswordResetToken | None":
        """Get a valid (non-expired, unused) token."""
        return cls.query.filter(
            cls.token == token, cls.used.is_(False), cls.expires_at > utcnow()
        ).first()

    def mark_used(self) -> None:
        """Mark the token as used."""
        self.used = True
        db.session.commit()

    def is_valid(self) -> bool:
        """Check if token is still valid."""
        return not self.used and self.expires_at > utcnow()

    def to_dict(self):
        return {
            "id": self.id,
            "user_id": self.user_id,
            "expires_at": self.expires_at.isoformat() if self.expires_at else None,
            "used": self.used,
        }


class AdminActionLog(db.Model):
    """Audit trail of moderation actions taken by admins."""

    __tablename__ = "admin_action_logs"

    id = db.Column(db.Integer, primary_key=True)
    admin_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    action = db.Column(db.String(50), nullable=False)
    target_type = db.Column(db.String(20), nullable=False)
    target_id = db.Column(db.Integer, nullable=False)
    reason = db.Column(db.Text, nullable=True)
    created_at = db.Column(db.DateTime, default=utcnow)

    admin = db.relationship("User", foreign_keys=[admin_id])

    @classmethod
    def record(cls, admin_id, action, target_type, target_id, reason=None):
        entry = cls(
            admin_id=admin_id,
            action=action,
            target_type=target_type,
            target_id=target_id,
            reason=reason,
        )
        db.session.add(entry)
        return entry

    def to_dict(self):
        return {
            "id": self.id,
            "admin_id": self.admin_id,
            "admin_username": self.admin.username if self.admin else None,
            "action": self.action,
            "target_type": self.target_type,
            "target_id": self.target_id,
            "reason": self.reason,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }


class Report(db.Model):
    """A user-submitted report flagging a post, comment, user, or listing for review."""

    __tablename__ = "reports"

    id = db.Column(db.Integer, primary_key=True)
    reporter_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    target_type = db.Column(db.String(20), nullable=False)  # post | comment | user | listing
    target_id = db.Column(db.Integer, nullable=False)
    reason = db.Column(db.String(30), nullable=False)
    details = db.Column(db.Text, nullable=True)
    status = db.Column(db.String(20), nullable=False, default="pending", server_default="pending")
    created_at = db.Column(db.DateTime, default=utcnow)
    resolved_at = db.Column(db.DateTime, nullable=True)
    resolved_by = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=True)

    reporter = db.relationship("User", foreign_keys=[reporter_id])
    resolver = db.relationship("User", foreign_keys=[resolved_by])

    __table_args__ = (
        db.UniqueConstraint(
            "reporter_id", "target_type", "target_id", name="unique_report_per_target"
        ),
    )

    def to_dict(self):
        return {
            "id": self.id,
            "reporter_id": self.reporter_id,
            "reporter_username": self.reporter.username if self.reporter else None,
            "target_type": self.target_type,
            "target_id": self.target_id,
            "reason": self.reason,
            "details": self.details,
            "status": self.status,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "resolved_at": self.resolved_at.isoformat() if self.resolved_at else None,
            "resolved_by": self.resolved_by,
        }


class MarketPrice(db.Model):
    """A user-submitted local crop/produce price report."""

    __tablename__ = "market_prices"

    id = db.Column(db.Integer, primary_key=True)
    crop = db.Column(db.String(60), nullable=False)
    price = db.Column(db.Float, nullable=False)
    unit = db.Column(db.String(40), nullable=False)
    location = db.Column(db.String(100), nullable=False)
    notes = db.Column(db.Text, nullable=True)
    posted_by = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    created_at = db.Column(db.DateTime, default=utcnow)

    poster = db.relationship("User", foreign_keys=[posted_by])

    def to_dict(self):
        return {
            "id": self.id,
            "crop": self.crop,
            "price": self.price,
            "unit": self.unit,
            "location": self.location,
            "notes": self.notes,
            "posted_by": self.posted_by,
            "poster_username": self.poster.username if self.poster else None,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }


class Listing(db.Model):
    """Produce for sale, or a buyer looking for some. Deals are struck in chat."""

    __tablename__ = "listings"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False, index=True)
    kind = db.Column(db.String(10), nullable=False)  # sell | buy
    crop = db.Column(db.String(60), nullable=False)
    quantity = db.Column(db.Float, nullable=False)
    unit = db.Column(db.String(40), nullable=False)
    # For one unit. Empty means the price is up for discussion.
    price = db.Column(db.Float, nullable=True)
    location = db.Column(db.String(100), nullable=False)
    notes = db.Column(db.Text, nullable=True)
    image_url = db.Column(db.String(255), nullable=True)
    created_at = db.Column(db.DateTime, default=utcnow, nullable=False)
    expires_at = db.Column(db.DateTime, nullable=False, index=True)
    closed_at = db.Column(db.DateTime, nullable=True)

    owner = db.relationship("User", foreign_keys=[user_id])

    @property
    def status(self):
        if self.closed_at:
            return "closed"
        return "open" if self.expires_at > utcnow() else "expired"

    def to_dict(self):
        return {
            "id": self.id,
            "user_id": self.user_id,
            "username": self.owner.username if self.owner else None,
            "kind": self.kind,
            "crop": self.crop,
            "quantity": self.quantity,
            "unit": self.unit,
            "price": self.price,
            "location": self.location,
            "notes": self.notes,
            "image_url": self.image_url,
            "status": self.status,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "expires_at": self.expires_at.isoformat() if self.expires_at else None,
        }
