"""Réponses JSON des erreurs JWT (cf. w3_Sécuriser les API-REST).

Flask-JWT-Extended 4.x utilise le terme blocklist à la place de blacklist
(cf. w3 §3, liste noire des jetons révoqués). Les messages sont renvoyés
avec la clé « message » (cf. JWT_ERROR_MESSAGE_KEY du cours).
"""

from flask import jsonify

from app.api.tokens import black_list


def register_jwt_handlers(jwt):
    """Branche les callbacks JWT sur le JWTManager de l'application."""

    @jwt.token_in_blocklist_loader
    def check_if_token_revoked(jwt_header, jwt_payload):
        """Vrai si le jeton (access ou refresh) est dans la liste noire."""
        return jwt_payload["jti"] in black_list

    @jwt.unauthorized_loader
    def missing_token(reason):
        return jsonify(message="Jeton d'accès manquant."), 401

    @jwt.invalid_token_loader
    def invalid_token(reason):
        return jsonify(message="Jeton d'accès invalide."), 422

    @jwt.expired_token_loader
    def expired_token(jwt_header, jwt_payload):
        return jsonify(message="Le jeton d'accès a expiré."), 401

    @jwt.revoked_token_loader
    def revoked_token(jwt_header, jwt_payload):
        return jsonify(message="Le jeton a été révoqué."), 401

    @jwt.needs_fresh_token_loader
    def needs_fresh_token(jwt_header, jwt_payload):
        return jsonify(message="Un jeton frais est requis."), 401
