"""Utilitaires de l'API REST FlaskDesk (sérialisation JSON, utilisateur JWT)."""

from flask_jwt_extended import get_jwt_identity
from flask_restful import abort

from app.extensions import db
from app.models import User


def current_api_user():
    """Retourne l'utilisateur porté par le JWT courant, ou coupe en 401.

    L'identité JWT est stockée en chaîne (identité = str(user.id)).
    """
    identity = get_jwt_identity()
    try:
        user_id = int(identity)
    except (TypeError, ValueError):
        abort(401, message="Jeton d'accès invalide.")
    user = db.session.get(User, user_id)
    if user is None or not user.is_active:
        abort(401, message="Compte introuvable ou désactivé.")
    return user


def isoformat(value):
    """Formate une date SQLAlchemy en ISO 8601, ou None."""
    return value.isoformat() if value is not None else None


def user_to_dict(user, include_email=True):
    """Représentation JSON d'un utilisateur (cf. w3 API-REST §3)."""
    data = {
        "id": user.id,
        "username": user.username,
        "role": user.role,
        "is_active": user.is_active,
        "created_at": isoformat(user.created_at),
    }
    if include_email:
        data["email"] = user.email
    return data


def ticket_to_dict(ticket):
    """Représentation JSON d'une demande (ticket)."""
    return {
        "id": ticket.id,
        "title": ticket.title,
        "description": ticket.description,
        "status": ticket.status,
        "priority": ticket.priority,
        "created_by_id": ticket.created_by_id,
        "created_by": ticket.creator.username if ticket.creator else None,
        "assigned_to_id": ticket.assigned_to_id,
        "assigned_to": ticket.agent.username if ticket.agent else None,
        "created_at": isoformat(ticket.created_at),
        "updated_at": isoformat(ticket.updated_at),
    }
