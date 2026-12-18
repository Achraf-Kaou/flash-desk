"""API REST de FlaskDesk : blueprint et Api Flask-RESTful.

Sources : w2_bd_gestion_donnees-API-REST (Api, add_resource) et
w3_Sécuriser les API-REST (JWT, tokens, refresh, revoke, /me).
"""

from flask_jwt_extended.exceptions import JWTExtendedException
from flask_restful import Api
from jwt.exceptions import PyJWTError
from flask import Blueprint


class FlaskDeskApi(Api):
    """Api Flask-RESTful qui laisse Flask répondre aux erreurs JWT.

    Flask-RESTful transforme par défaut toute exception non HTTP en
    réponse 500. Or Flask-JWT-Extended enregistre ses gestionnaires
    (401/422 JSON) sur l'application Flask pour des exceptions comme
    RevokedTokenError ou ExpiredSignatureError. On relance donc ces
    exceptions vers le gestionnaire Flask d'origine (error_router).
    """

    def handle_error(self, e):
        if isinstance(e, (JWTExtendedException, PyJWTError)):
            raise e
        return super().handle_error(e)


api_bp = Blueprint("api", __name__)
api = FlaskDeskApi(api_bp)

# Import en bas de module pour enregistrer les ressources sur `api`
# (cf. Mega-Tutorial ch.15.1, évite les dépendances circulaires).
from app.api import routes  # noqa: E402,F401
