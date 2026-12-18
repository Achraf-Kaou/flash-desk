"""Ressources JWT : /token, /refresh, /revoke (cf. w3 API-REST §4 et §3).

- TokenResource : connexion par e-mail + mot de passe, jeton d'accès
  frais (fresh=True) et jeton d'actualisation (refresh), avec les
  revendications username et role (additional_claims, cf. cours §4).
- RefreshResource : nouveau jeton d'accès à partir du refresh token.
- RevokeResource : ajoute le jti du jeton courant à la liste noire en
  mémoire `black_list` (cf. w3 §3 « Test de la fonction Logout »).
"""

from http import HTTPStatus

from flask import current_app, request
from flask_jwt_extended import (
    create_access_token,
    create_refresh_token,
    get_jwt,
    jwt_required,
)
from flask_restful import Resource, abort

from app.api.utils import current_api_user
from app.models import User

# Liste noire en mémoire des jti révoqués (cf. w3 : black_list = set()).
# Elle est vidée au redémarrage du serveur : à remplacer par une table
# ou Redis en production.
black_list = set()


def _claims_for(user):
    """Revendications additionnelles du jeton (cf. w3 additional_claims)."""
    return {"username": user.username, "role": user.role}


def _token_response(user):
    """Construit la réponse JSON de connexion (access + refresh)."""
    access_token = create_access_token(
        identity=str(user.id),
        additional_claims=_claims_for(user),
        fresh=True,
    )
    refresh_token = create_refresh_token(identity=str(user.id))
    expires = current_app.config["JWT_ACCESS_TOKEN_EXPIRES"]
    expires_in = int(expires.total_seconds()) if expires else None
    return (
        {
            "access_token": access_token,
            "refresh_token": refresh_token,
            "token_type": "Bearer",
            "expires_in": expires_in,
        },
        HTTPStatus.OK,
    )


class TokenResource(Resource):
    """POST /api/token : connexion et obtention des jetons."""

    def post(self):
        data = request.get_json(silent=True)
        if not isinstance(data, dict):
            abort(400, message="Corps JSON invalide.")

        email = (data.get("email") or "").strip().lower()
        password = data.get("password") or ""
        user = User.query.filter_by(email=email).first()

        if user is None or not password or not user.check_password(password):
            abort(
                401,
                message="E-mail ou mot de passe incorrect.",
            )
        if not user.is_active:
            abort(401, message="Ce compte est désactivé.")

        return _token_response(user)


class RefreshResource(Resource):
    """POST /api/refresh : nouveau jeton d'accès (non frais)."""

    @jwt_required(refresh=True)
    def post(self):
        user = current_api_user()
        token = create_access_token(
            identity=str(user.id),
            additional_claims=_claims_for(user),
            fresh=False,
        )
        return {"access_token": token}, HTTPStatus.OK


class RevokeResource(Resource):
    """POST /api/revoke : révoque le jeton d'accès courant."""

    @jwt_required()
    def post(self):
        jti = get_jwt()["jti"]
        black_list.add(jti)
        return {"message": "Déconnexion réussie, jeton révoqué."}, HTTPStatus.OK
