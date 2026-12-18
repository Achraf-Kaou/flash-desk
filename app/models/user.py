"""Modèle User de FlaskDesk (cf. Mega-Tutorial ch.4.4, ch.5.3 ; TD2)."""

from datetime import datetime, timezone
from time import time

import jwt
from flask import current_app
from flask_login import UserMixin
from werkzeug.security import check_password_hash, generate_password_hash

from app.extensions import db

# Rôles applicatifs (cf. Mini-projet.pdf : admin, agent, utilisateur)
ROLE_ADMIN = "admin"
ROLE_AGENT = "agent"
ROLE_USER = "user"
ROLES = (ROLE_ADMIN, ROLE_AGENT, ROLE_USER)


def utcnow():
    """Horodatage UTC courant pour created_at / updated_at."""
    return datetime.now(timezone.utc)


class User(UserMixin, db.Model):
    """Compte utilisateur : rôle unique, mot de passe haché (werkzeug)."""

    __tablename__ = "users"

    id = db.Column(db.Integer, primary_key=True)

    username = db.Column(db.String(80), unique=True, nullable=False, index=True)
    email = db.Column(db.String(120), unique=True, nullable=False, index=True)

    # Hachage Werkzeug (cf. w3_Sécurité avec Flask, ch.5.1)
    password_hash = db.Column(db.String(255), nullable=False)

    # Rôle applicatif : "admin", "agent" ou "user"
    role = db.Column(db.String(20), default=ROLE_USER, nullable=False)

    # Hérite du comportement attendu par Flask-Login
    is_active = db.Column(db.Boolean, default=True, nullable=False)

    # Nom du fichier photo dans le dossier des uploads (cf. TD3)
    photo = db.Column(db.String(255), nullable=True)

    created_at = db.Column(
        db.DateTime(timezone=True), default=utcnow, nullable=False
    )
    updated_at = db.Column(
        db.DateTime(timezone=True),
        default=utcnow,
        onupdate=utcnow,
        nullable=False,
    )

    # --- Relations ---
    # Tickets créés par l'utilisateur (auteur)
    created_tickets = db.relationship(
        "Ticket",
        foreign_keys="Ticket.created_by_id",
        back_populates="creator",
    )

    # Tickets affectés à l'utilisateur (agent), cf. ch.21 Message foreign_keys
    assigned_tickets = db.relationship(
        "Ticket",
        foreign_keys="Ticket.assigned_to_id",
        back_populates="agent",
    )

    # Commentaires rédigés
    comments = db.relationship("Comment", back_populates="author")

    # Pièces jointes déposées
    attachments = db.relationship("Attachment", back_populates="uploaded_by")

    # Journal d'activité
    activity_logs = db.relationship("ActivityLog", back_populates="user")

    def set_password(self, password):
        """Hache et stocke le mot de passe (cf. ch.5.1)."""
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        """Vérifie un mot de passe en clair contre le hachage stocké."""
        return check_password_hash(self.password_hash, password)

    def has_role(self, role_name):
        """Indique si l'utilisateur possède le rôle demandé."""
        return self.role == role_name

    def get_reset_password_token(self, expires_in=600):
        """Génère un jeton JWT signé pour la réinitialisation (cf. w4 §3.2).

        Le payload contient l'identifiant utilisateur et la date d'expiration
        (10 minutes par défaut). PyJWT 2.x renvoie directement une chaîne :
        le .decode('utf-8') du cours (PyJWT 1.x) est supprimé (cf. README).
        """
        return jwt.encode(
            {"reset_password": self.id, "exp": time() + expires_in},
            current_app.config["SECRET_KEY"],
            algorithm="HS256",
        )

    @staticmethod
    def verify_reset_password_token(token):
        """Vérifie le jeton et retourne l'utilisateur, ou None si invalide.

        Corrige Query.get() (obsolète) par db.session.get() (cf. README,
        écarts connus).
        """
        try:
            user_id = jwt.decode(
                token,
                current_app.config["SECRET_KEY"],
                algorithms=["HS256"],
            )["reset_password"]
        except (jwt.PyJWTError, KeyError):
            return None
        return db.session.get(User, user_id)

    def __str__(self):
        """Représentation lisible (style TD2/TD3)."""
        return self.username

    def __repr__(self):
        return f"<User {self.username} ({self.role})>"
