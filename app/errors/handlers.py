"""Gestionnaires d'erreurs HTTP de FlaskDesk.

Sources : Mega-Tutorial ch.7.3 (pages d'erreur personnalisées 404/500,
rollback de la session), ch.7.5 (journalisation), ch.15.1 (blueprint),
ch.23.7 (contrôle d'accès).
"""

from flask import current_app, jsonify, render_template, request

from app.errors import errors_bp
from app.extensions import db


@errors_bp.app_errorhandler(403)
def forbidden_error(error):
    """Page 403 : l'utilisateur connecté n'a pas le rôle ou la propriété requis.

    Le contrôle est fait par `roles_required` ou par la matrice
    `app/permissions.py` (abort(403), cf. ch.23.7).
    """
    current_app.logger.warning("403 : accès refusé sur %s", request.path)
    return render_template("errors/403.html"), 403


@errors_bp.app_errorhandler(404)
def not_found_error(error):
    """Page 404 : URL ou ressource inexistante (cf. ch.7.3).

    Sous /api, la réponse reste en JSON pour les clients de l'API REST
    (cf. w3_Sécuriser les API-REST).
    """
    current_app.logger.warning("404 : page introuvable %s", request.path)
    if request.path.startswith("/api/"):
        return jsonify(message="Ressource introuvable."), 404
    return render_template("errors/404.html"), 404


@errors_bp.app_errorhandler(413)
def request_entity_too_large_error(error):
    """Page 413 : fichier plus gros que MAX_CONTENT_LENGTH (cf. ch.7.3)."""
    return render_template("errors/413.html"), 413


@errors_bp.app_errorhandler(500)
def internal_server_error(error):
    """Page 500 : erreur interne, session annulée et journalisée (ch.7.3).

    Le rollback remet la session SQLAlchemy dans un état propre avant le
    rendu du gabarit (cf. ch.7.3, Listing 7.1).
    """
    db.session.rollback()
    original = getattr(error, "original_exception", None) or error
    current_app.logger.error("Erreur serveur : %s", original)
    return render_template("errors/500.html"), 500
