"""Ressources demandes (tickets) de l'API REST FlaskDesk.

La matrice de permissions de app/permissions.py s'applique :
- consultation : auteur, agent, admin ;
- contenu : auteur ou admin ;
- statut et affectation : agent ou admin ;
- suppression : admin uniquement.
"""

from http import HTTPStatus

from flask import current_app, request
from flask_jwt_extended import jwt_required
from flask_restful import Resource, abort

from app.api.utils import current_api_user, ticket_to_dict
from app.extensions import db
from app.models import (
    PRIORITIES,
    PRIORITY_MEDIUM,
    ROLE_AGENT,
    STATUSES,
    STATUS_PENDING,
    ActivityLog,
    Ticket,
    User,
)
from app.permissions import (
    can_assign_ticket,
    can_change_status,
    can_delete_ticket,
    can_edit_ticket,
    can_view_ticket,
    visible_tickets_query,
)
from app.uploads import remove_ticket_files

CONTENT_FIELDS = {"title", "description", "priority"}
MANAGEMENT_FIELDS = {"status", "assigned_to"}


def _get_ticket_or_404(ticket_id):
    ticket = db.session.get(Ticket, ticket_id)
    if ticket is None:
        abort(404, message="Demande introuvable.")
    return ticket


def _log(action, description, user, ticket):
    db.session.add(
        ActivityLog(
            action=action,
            description=description,
            user_id=user.id,
            ticket_id=ticket.id,
        )
    )


def _validate_title(value):
    if not isinstance(value, str):
        abort(400, message="Le titre doit être une chaîne de caractères.")
    value = value.strip()
    if len(value) < 3 or len(value) > 150:
        abort(
            400,
            message="Le titre doit contenir 3 à 150 caractères.",
        )
    return value


def _validate_description(value):
    if not isinstance(value, str):
        abort(400, message="La description doit être une chaîne.")
    value = value.strip()
    if len(value) < 5:
        abort(
            400,
            message="La description doit contenir au moins 5 caractères.",
        )
    return value


class TicketListResource(Resource):
    """GET /api/tickets (liste filtrée) et POST /api/tickets."""

    @jwt_required()
    def get(self):
        user = current_api_user()
        page = request.args.get("page", 1, type=int)
        per_page = request.args.get(
            "per_page",
            current_app.config["TICKETS_PER_PAGE"],
            type=int,
        )
        per_page = max(1, min(per_page, 100))

        query = visible_tickets_query(Ticket.query, user)

        status = request.args.get("status", "").strip()
        if status in STATUSES:
            query = query.filter(Ticket.status == status)
        priority = request.args.get("priority", "").strip()
        if priority in PRIORITIES:
            query = query.filter(Ticket.priority == priority)
        search = request.args.get("q", "").strip()
        if search:
            query = query.filter(Ticket.title.ilike(f"%{search}%"))

        query = query.order_by(Ticket.created_at.desc(), Ticket.id.desc())
        pagination = query.paginate(
            page=page, per_page=per_page, error_out=False
        )
        return (
            {
                "tickets": [ticket_to_dict(t) for t in pagination.items],
                "meta": {
                    "page": pagination.page,
                    "per_page": pagination.per_page,
                    "pages": pagination.pages,
                    "total": pagination.total,
                    "has_next": pagination.has_next,
                    "has_prev": pagination.has_prev,
                },
            },
            HTTPStatus.OK,
        )

    @jwt_required()
    def post(self):
        user = current_api_user()
        data = request.get_json(silent=True)
        if not isinstance(data, dict):
            abort(400, message="Corps JSON invalide.")

        title = _validate_title(data.get("title"))
        description = _validate_description(data.get("description"))
        priority = data.get("priority", PRIORITY_MEDIUM)
        if priority not in PRIORITIES:
            abort(
                400,
                message="Priorité invalide (Basse, Moyenne ou Haute).",
            )

        ticket = Ticket(
            title=title,
            description=description,
            priority=priority,
            status=STATUS_PENDING,
            created_by_id=user.id,
        )
        db.session.add(ticket)
        db.session.flush()
        _log(
            "ticket_created",
            f"Création de la demande « {ticket.title} »",
            user,
            ticket,
        )
        db.session.commit()
        return ticket_to_dict(ticket), HTTPStatus.CREATED


class TicketResource(Resource):
    """GET, PUT et DELETE /api/tickets/<id>."""

    @jwt_required()
    def get(self, ticket_id):
        user = current_api_user()
        ticket = _get_ticket_or_404(ticket_id)
        if not can_view_ticket(user, ticket):
            abort(403, message="Accès refusé à cette demande.")
        return ticket_to_dict(ticket), HTTPStatus.OK

    @jwt_required()
    def put(self, ticket_id):
        user = current_api_user()
        ticket = _get_ticket_or_404(ticket_id)
        data = request.get_json(silent=True)
        if not isinstance(data, dict) or not data:
            abort(400, message="Corps JSON invalide ou vide.")

        unknown = set(data) - CONTENT_FIELDS - MANAGEMENT_FIELDS
        if unknown:
            abort(
                400,
                message=f"Champ(s) non reconnu(s) : {', '.join(sorted(unknown))}.",
            )

        # Contrôles d'autorisation selon les champs demandés
        if CONTENT_FIELDS & set(data) and not can_edit_ticket(user, ticket):
            abort(
                403,
                message="Vous ne pouvez pas modifier le contenu de cette demande.",
            )
        if "status" in data and not can_change_status(user, ticket):
            abort(
                403,
                message="Vous ne pouvez pas changer le statut de cette demande.",
            )
        if "assigned_to" in data and not can_assign_ticket(user, ticket):
            abort(
                403,
                message="Vous ne pouvez pas affecter cette demande.",
            )

        # Validation complète avant toute modification
        new_title = (
            _validate_title(data["title"]) if "title" in data else None
        )
        new_description = (
            _validate_description(data["description"])
            if "description" in data
            else None
        )
        new_priority = data.get("priority")
        if "priority" in data and new_priority not in PRIORITIES:
            abort(
                400,
                message="Priorité invalide (Basse, Moyenne ou Haute).",
            )
        new_status = data.get("status")
        if "status" in data and new_status not in STATUSES:
            abort(400, message="Statut invalide.")

        new_agent = None
        agent_provided = "assigned_to" in data
        if agent_provided and data["assigned_to"] is not None:
            agent_id = data["assigned_to"]
            if isinstance(agent_id, bool) or not isinstance(agent_id, int):
                abort(400, message="Identifiant d'agent invalide.")
            new_agent = db.session.get(User, agent_id)
            if (
                new_agent is None
                or new_agent.role != ROLE_AGENT
                or not new_agent.is_active
            ):
                abort(400, message="L'agent désigné est invalide.")

        # Application des changements
        if new_title is not None and new_title != ticket.title:
            ticket.title = new_title
            _log(
                "ticket_updated",
                f"Modification de la demande « {ticket.title} »",
                user,
                ticket,
            )
        if new_description is not None and new_description != ticket.description:
            ticket.description = new_description
            _log("ticket_updated", "Description modifiée", user, ticket)
        if "priority" in data and new_priority != ticket.priority:
            ticket.priority = new_priority
            _log(
                "ticket_updated",
                f"Priorité passée à « {new_priority} »",
                user,
                ticket,
            )
        if "status" in data and new_status != ticket.status:
            ticket.status = new_status
            _log(
                "status_changed",
                f"Statut passé à « {ticket.status} »",
                user,
                ticket,
            )
        if agent_provided:
            new_agent_id = new_agent.id if new_agent is not None else None
            if new_agent_id != ticket.assigned_to_id:
                ticket.assigned_to_id = new_agent_id
                if new_agent is None:
                    _log("ticket_unassigned", "Demande désaffectée", user, ticket)
                else:
                    _log(
                        "ticket_assigned",
                        f"Affectation à {new_agent.username}",
                        user,
                        ticket,
                    )

        db.session.commit()
        return ticket_to_dict(ticket), HTTPStatus.OK

    @jwt_required()
    def delete(self, ticket_id):
        user = current_api_user()
        ticket = _get_ticket_or_404(ticket_id)
        if not can_delete_ticket(user):
            abort(
                403,
                message="Suppression réservée à l'administrateur.",
            )
        remove_ticket_files(ticket)
        db.session.delete(ticket)
        db.session.commit()
        # 204 : succès sans corps de réponse (cf. cours API-REST)
        return "", HTTPStatus.NO_CONTENT
