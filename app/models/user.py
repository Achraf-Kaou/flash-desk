from datetime import datetime, timezone

from flask_login import UserMixin
from werkzeug.security import (
    generate_password_hash,
    check_password_hash
)

from app.extensions import db


# Table d'association entre utilisateurs et rôles
user_roles = db.Table(
    "user_roles",

    db.Column(
        "user_id",
        db.Integer,
        db.ForeignKey("users.id", ondelete="CASCADE"),
        primary_key=True
    ),

    db.Column(
        "role_id",
        db.Integer,
        db.ForeignKey("roles.id", ondelete="CASCADE"),
        primary_key=True
    )
)


class User(UserMixin, db.Model):

    __tablename__ = "users"

    id = db.Column(db.Integer, primary_key=True)

    username = db.Column(
        db.String(80),
        unique=True,
        nullable=False
    )

    email = db.Column(
        db.String(120),
        unique=True,
        nullable=False,
        index=True
    )

    password_hash = db.Column(
        db.String(255),
        nullable=False
    )

    first_name = db.Column(db.String(80))

    last_name = db.Column(db.String(80))

    is_active_account = db.Column(
        db.Boolean,
        default=True,
        nullable=False
    )

    created_at = db.Column(
        db.DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc)
    )

    # Relations
    roles = db.relationship(
        "Role",
        secondary=user_roles,
        back_populates="users"
    )

    created_tickets = db.relationship(
        "Ticket",
        foreign_keys="Ticket.created_by_id",
        back_populates="creator"
    )

    assigned_tickets = db.relationship(
        "Ticket",
        foreign_keys="Ticket.assigned_to_id",
        back_populates="agent"
    )

    comments = db.relationship(
        "Comment",
        back_populates="author"
    )

    def set_password(self, password):
        """Hache le mot de passe avant son stockage."""
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        """Vérifie le mot de passe fourni."""
        return check_password_hash(self.password_hash, password)

    def has_role(self, role_name):
        """Vérifie si l'utilisateur possède un rôle."""
        return any(role.name == role_name for role in self.roles)

    def add_role(self, role):
        """Attribue un rôle à l'utilisateur."""
        if role not in self.roles:
            self.roles.append(role)

    def __repr__(self):
        return f"<User {self.username}>"