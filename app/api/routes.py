"""Déclaration des routes de l'API REST FlaskDesk (Flask-RESTful).

Cf. w2_bd_gestion_donnees-API-REST (api.add_resource) et
w3_Sécuriser les API-REST (token, refresh, revoke, me, users).
"""

from flask import jsonify

from app.api import api, api_bp
from app.api.tickets import TicketListResource, TicketResource
from app.api.tokens import RefreshResource, RevokeResource, TokenResource
from app.api.users import MeResource, UserListResource, UserResource


@api_bp.route("/health", methods=["GET"])
def health():
    """Contrôle de santé public de l'API."""
    return jsonify({
        "application": "FlaskDesk",
        "status": "running",
        "version": "1.0.0"
    }), 200


api.add_resource(TokenResource, "/token")
api.add_resource(RefreshResource, "/refresh")
api.add_resource(RevokeResource, "/revoke")
api.add_resource(MeResource, "/me")
api.add_resource(UserListResource, "/users")
api.add_resource(UserResource, "/users/<int:user_id>")
api.add_resource(TicketListResource, "/tickets")
api.add_resource(TicketResource, "/tickets/<int:ticket_id>")
