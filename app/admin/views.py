"""Vues Flask-Admin sécurisées de FlaskDesk (cf. TD2, Mega-Tutorial ch.23.7).

Toutes les vues (accueil, gestion des utilisateurs, gestion des demandes)
appliquent le même contrôle d'accès : un visiteur non connecté est redirigé
vers la connexion (cf. ch.5.7), un utilisateur connecté sans le rôle admin
reçoit un HTTP 403 (cf. ch.23.7 : « I return a 403 error response, which
indicates that the client does not have permission to carry out the
requested operation »).
"""

from flask import abort, redirect, request, url_for
from flask_admin import Admin, AdminIndexView
from flask_admin.contrib.sqla import ModelView
from flask_admin.contrib.sqla.validators import Unique
from flask_login import current_user
from wtforms import PasswordField
from wtforms.validators import Length, Optional, ValidationError

from app.extensions import db
from app.models import (
    PRIORITIES,
    ROLE_ADMIN,
    STATUSES,
    Ticket,
    User,
)

# Compatibilité Flask-Admin 1.6.1 / WTForms 3.3 : WTForms attend un
# dictionnaire dans `field_flags`, Flask-Admin fournit un tuple pour son
# validateur Unique (cf. README, écarts connus).
if isinstance(Unique.field_flags, tuple):
    Unique.field_flags = {"unique": True}


class AdminAccessMixin:
    """Contrôle d'accès commun à toutes les vues Flask-Admin (rôle admin)."""

    def is_accessible(self):
        """Seul un utilisateur connecté ayant le rôle admin accède à la vue."""
        return current_user.is_authenticated and current_user.has_role(
            ROLE_ADMIN
        )

    def inaccessible_callback(self, name, **kwargs):
        """Anonyme : redirection vers la connexion. Autre rôle : 403."""
        if not current_user.is_authenticated:
            return redirect(url_for("auth.login", next=request.url))
        abort(403)


class SecureAdminIndexView(AdminAccessMixin, AdminIndexView):
    """Page d'accueil de Flask-Admin réservée au rôle admin (TD2)."""


class SecureModelView(AdminAccessMixin, ModelView):
    """Base des vues de modèles : accès et actions réservés au rôle admin.

    Comme l'index, chaque vue de modèle vérifie `is_accessible()` avant
    d'exécuter une action : liste, création, édition, détail, suppression
    et actions groupées (cf. ch.23.7, protection par vue).
    """


class UserAdmin(SecureModelView):
    """Gestion des comptes utilisateurs (TD2 : colonnes, champs, filtres)."""

    # Colonnes affichées dans la liste (jamais le hachage du mot de passe)
    column_list = ("id", "username", "email", "role", "is_active", "created_at")
    column_searchable_list = ("username", "email")
    column_filters = ("role", "is_active")
    column_default_sort = ("username", False)
    page_size = 20

    # Champs masqués du formulaire : hachage, horodatages et relations
    form_excluded_columns = (
        "password_hash",
        "created_at",
        "updated_at",
        "created_tickets",
        "assigned_tickets",
        "comments",
        "attachments",
        "activity_logs",
    )

    # Champ supplémentaire non stocké tel quel : le mot de passe est haché
    form_extra_fields = {
        "new_password": PasswordField(
            "Nouveau mot de passe",
            validators=[
                Optional(),
                Length(
                    min=8,
                    message="Le mot de passe doit contenir au moins 8 caractères.",
                ),
            ],
        )
    }

    def on_model_change(self, form, model, is_created):
        """Hache le mot de passe saisi (cf. ch.5.1, w3_Sécurité avec Flask).

        À la création, un mot de passe est obligatoire. En édition, un champ
        laissé vide conserve le hachage existant.
        """
        password = form.new_password.data
        if password:
            model.set_password(password)
        elif is_created:
            raise ValidationError(
                "Le mot de passe est obligatoire à la création du compte."
            )

    def on_model_delete(self, model):
        """Empêche l'admin connecté de supprimer son propre compte."""
        if model.id == current_user.id:
            raise ValidationError(
                "Vous ne pouvez pas supprimer votre propre compte."
            )


class TicketAdmin(SecureModelView):
    """Gestion des demandes (colonnes, recherche, filtres, statut, priorité)."""

    column_list = (
        "id",
        "title",
        "status",
        "priority",
        "creator",
        "agent",
        "created_at",
    )
    column_searchable_list = ("title", "description")
    column_filters = ("status", "priority", "created_at")
    column_default_sort = ("created_at", True)
    page_size = 20

    # Champs masqués du formulaire : relations enfants et horodatages
    form_excluded_columns = (
        "attachments",
        "comments",
        "activity_logs",
        "created_at",
        "updated_at",
    )

    # Listes fermées : seulement les statuts et priorités du cahier des charges
    form_choices = {
        "status": [(statut, statut) for statut in STATUSES],
        "priority": [(priorite, priorite) for priorite in PRIORITIES],
    }


def init_admin(app):
    """Crée l'interface Flask-Admin de l'application et enregistre ses vues.

    Une instance `Admin` est créée par application : les vues Utilisateurs et
    Demandes sont rattachées une seule fois et ne sont pas partagées entre
    deux applications (cf. ch.15.3 et ch.15.4, tests unittest).
    """
    admin = Admin(name="FlaskDesk Admin", template_mode="bootstrap3")
    admin.init_app(app, index_view=SecureAdminIndexView())
    admin.add_view(
        UserAdmin(User, db.session, endpoint="user", name="Utilisateurs")
    )
    admin.add_view(
        TicketAdmin(Ticket, db.session, endpoint="ticket", name="Demandes")
    )
    app.extensions["flaskdesk_admin"] = admin
    return admin
