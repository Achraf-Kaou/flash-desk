"""Ressources utilisateurs de l'API REST (cf. w3 API-REST §3 et /me).

- POST /api/users : inscription publique, rôle user imposé (cf. w3 §3 b).
- GET /api/users : liste réservée à l'administrateur.
- GET /api/users/<id> : données complètes pour soi-même ou l'admin,
  sinon seulement id et username (cf. w3 §4 h).
- GET /api/me : profil complet de l'utilisateur authentifié (cf. w3 §4).
"""

from http import HTTPStatus

from email_validator import EmailNotValidError, validate_email
from flask import request
from flask_jwt_extended import jwt_required
from flask_restful import Resource, abort

from app.api.utils import current_api_user, user_to_dict
from app.extensions import db
from app.models import ROLE_ADMIN, ROLE_USER, User


class UserListResource(Resource):
    """GET /api/users (admin) et POST /api/users (inscription)."""

    @jwt_required()
    def get(self):
        admin = current_api_user()
        if admin.role != ROLE_ADMIN:
            abort(403, message="Accès réservé à l'administrateur.")
        users = User.query.order_by(User.id).all()
        return (
            {
                "users": [user_to_dict(u) for u in users],
                "total": len(users),
            },
            HTTPStatus.OK,
        )

    def post(self):
        data = request.get_json(silent=True)
        if not isinstance(data, dict):
            abort(400, message="Corps JSON invalide.")

        username = (data.get("username") or "").strip()
        email = (data.get("email") or "").strip().lower()
        password = data.get("password") or ""

        if not username or len(username) < 3 or len(username) > 80:
            abort(
                400,
                message="Le nom d'utilisateur doit contenir 3 à 80 caractères.",
            )
        if not email:
            abort(400, message="L'adresse e-mail est obligatoire.")
        try:
            # Même contrôle que le formulaire web : pas de test DNS
            validate_email(email, check_deliverability=False)
        except EmailNotValidError:
            abort(400, message="Adresse e-mail invalide.")
        if len(password) < 8 or len(password) > 128:
            abort(
                400,
                message="Le mot de passe doit contenir 8 à 128 caractères.",
            )

        if User.query.filter_by(username=username).first() is not None:
            abort(400, message="Nom d'utilisateur déjà utilisé.")
        if User.query.filter_by(email=email).first() is not None:
            abort(400, message="Adresse e-mail déjà utilisée.")

        user = User(username=username, email=email, role=ROLE_USER)
        user.set_password(password)
        db.session.add(user)
        db.session.commit()

        return (
            {
                "id": user.id,
                "username": user.username,
                "email": user.email,
                "role": user.role,
            },
            HTTPStatus.CREATED,
        )


class UserResource(Resource):
    """GET /api/users/<id> : profil complet pour soi ou l'admin."""

    @jwt_required()
    def get(self, user_id):
        current = current_api_user()
        user = db.session.get(User, user_id)
        if user is None:
            abort(404, message="Utilisateur introuvable.")

        # Cf. w3 §4 h : l'e-mail n'est visible que par l'utilisateur lui-même
        # (ou par l'administrateur).
        if current.id == user.id or current.role == ROLE_ADMIN:
            return user_to_dict(user, include_email=True), HTTPStatus.OK
        return (
            {"id": user.id, "username": user.username},
            HTTPStatus.OK,
        )


class MeResource(Resource):
    """GET /api/me : profil de l'utilisateur authentifié."""

    @jwt_required()
    def get(self):
        user = current_api_user()
        return user_to_dict(user, include_email=True), HTTPStatus.OK
