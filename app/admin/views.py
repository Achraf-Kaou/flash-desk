"""Vues Flask-Admin sécurisées de FlaskDesk (cf. TD2, Mega-Tutorial ch.23.7)."""

from flask import abort, redirect, request, url_for
from flask_admin import AdminIndexView
from flask_login import current_user

from app.models.user import ROLE_ADMIN


class SecureAdminIndexView(AdminIndexView):
    """Page d'accueil de Flask-Admin réservée au rôle admin.

    - Visiteur non connecté : redirection vers la connexion (ch.5.7).
    - Utilisateur connecté sans le rôle admin : HTTP 403 (ch.23.7).
    """

    def is_accessible(self):
        return current_user.is_authenticated and current_user.has_role(
            ROLE_ADMIN
        )

    def inaccessible_callback(self, name, **kwargs):
        if not current_user.is_authenticated:
            return redirect(url_for("auth.login", next=request.url))
        abort(403)
