"""Matrice des autorisations par propriété et par rôle (FlaskDesk).

Source : Mini-projet.pdf (gestion des rôles) et Mega-Tutorial ch.23.7
(contrôle de propriété : un utilisateur ne modifie pas la ressource d'un
autre, sinon 403).

Matrice appliquée aux demandes (tickets) :

| Rôle  | Consultation          | Contenu (titre, description) | Statut / affectation |
| ----- | --------------------- | ---------------------------- | -------------------- |
| user  | ses demandes          | ses demandes                 | non                  |
| agent | toutes les demandes   | non                          | toutes les demandes  |
| admin | toutes les demandes   | toutes les demandes          | toutes les demandes  |

La suppression d'une demande est réservée à l'admin.

Pièces jointes : l'ajout suit la consultation (auteur, agent, admin) ;
la suppression est réservée à l'admin ou à l'auteur du dépôt.
"""

from app.models.ticket import Ticket
from app.models.user import ROLE_ADMIN, ROLE_AGENT


def _is_authenticated(user):
    """Indique si l'utilisateur est présent et authentifié."""
    return user is not None and bool(getattr(user, "is_authenticated", False))


def can_view_ticket(user, ticket):
    """Consultation d'une demande : admin, agent ou auteur de la demande."""
    if not _is_authenticated(user) or ticket is None:
        return False
    if user.role in (ROLE_ADMIN, ROLE_AGENT):
        return True
    return ticket.created_by_id == user.id


def can_edit_ticket(user, ticket):
    """Modification du contenu : admin ou auteur de la demande."""
    if not _is_authenticated(user) or ticket is None:
        return False
    if user.role == ROLE_ADMIN:
        return True
    return ticket.created_by_id == user.id


def can_manage_ticket(user):
    """Gestion du statut et de l'affectation : admin ou agent."""
    if not _is_authenticated(user):
        return False
    return user.role in (ROLE_ADMIN, ROLE_AGENT)


def can_change_status(user, ticket=None):
    """Changement de statut : admin ou agent (cf. matrice)."""
    return can_manage_ticket(user)


def can_assign_ticket(user, ticket=None):
    """Affectation à un agent : admin ou agent (cf. matrice)."""
    return can_manage_ticket(user)


def can_delete_ticket(user):
    """Suppression d'une demande : admin uniquement."""
    if not _is_authenticated(user):
        return False
    return user.role == ROLE_ADMIN


def visible_tickets_query(query, user):
    """Filtre une requête de demandes selon le rôle (cf. matrice).

    - admin et agent : toutes les demandes ;
    - utilisateur : uniquement les demandes dont il est l'auteur.
    """
    if not _is_authenticated(user):
        return query.filter(Ticket.id == 0)
    if user.role in (ROLE_ADMIN, ROLE_AGENT):
        return query
    return query.filter(Ticket.created_by_id == user.id)


def can_upload_attachment(user, ticket):
    """Ajout d'une pièce jointe : mêmes droits que la consultation."""
    return can_view_ticket(user, ticket)


def can_delete_attachment(user, attachment):
    """Suppression d'une pièce jointe : admin ou auteur du dépôt."""
    if not _is_authenticated(user) or attachment is None:
        return False
    if user.role == ROLE_ADMIN:
        return True
    return attachment.uploaded_by_id == user.id
