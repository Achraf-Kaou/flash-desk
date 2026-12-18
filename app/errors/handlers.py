"""Gestionnaires d'erreurs HTTP de FlaskDesk (cf. Mega-Tutorial ch.7.3 et 15.1)."""

from flask import render_template

from app.errors import errors_bp


@errors_bp.app_errorhandler(403)
def forbidden_error(error):
    """Page 403 : l'utilisateur connecté n'a pas le rôle ou la propriété requis.

    Le contrôle est fait par `roles_required` ou par la matrice
    `app/permissions.py` (abort(403), cf. ch.23.7).
    """
    return render_template("errors/403.html"), 403


@errors_bp.app_errorhandler(413)
def request_entity_too_large_error(error):
    """Page 413 : fichier plus gros que MAX_CONTENT_LENGTH (cf. ch.7.3)."""
    return render_template("errors/413.html"), 413
