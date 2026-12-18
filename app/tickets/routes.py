"""Routes des demandes (tickets) de FlaskDesk (phase 5).

CRUD complet avec pagination, filtres, contrôle de rôle et de propriété
(cf. Mega-Tutorial ch.9.4-9.5 pour la pagination, ch.23.7 pour le 403,
app/permissions.py pour la matrice).
"""

import os

from flask import (
    Blueprint,
    abort,
    current_app,
    flash,
    redirect,
    render_template,
    request,
    url_for,
)
from flask_login import current_user, login_required

from app.auth.decorators import roles_required
from app.extensions import db
from app.forms import (
    DeleteTicketForm,
    TicketAssignForm,
    TicketForm,
    TicketStatusForm,
)
from app.models import (
    PRIORITIES,
    ROLE_ADMIN,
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

tickets_bp = Blueprint("tickets", __name__, url_prefix="/tickets")


def _get_ticket_or_404(ticket_id):
    """Charge une demande ou renvoie 404."""
    ticket = db.session.get(Ticket, ticket_id)
    if ticket is None:
        abort(404)
    return ticket


def _log(action, description, ticket=None):
    """Ajoute une entrée à l'historique (cf. modèle ActivityLog)."""
    db.session.add(
        ActivityLog(
            action=action,
            description=description,
            user_id=current_user.id,
            ticket_id=ticket.id if ticket is not None else None,
        )
    )


def _page_url(page):
    """Construit une URL de pagination en conservant les filtres actifs."""
    args = request.args.to_dict()
    args["page"] = page
    return url_for("tickets.index", **args)


@tickets_bp.route("/")
@login_required
def index():
    """Liste paginée et filtrée des demandes visibles par l'utilisateur.

    Pagination : query.paginate(page=..., per_page=..., error_out=False)
    avec le paramètre d'URL `page` (cf. ch.9.4-9.5, README écarts connus).
    Filtres GET : q (titre), status, priority.
    """
    page = request.args.get("page", 1, type=int)

    query = visible_tickets_query(Ticket.query, current_user)

    # Filtre sur le statut, uniquement si la valeur est autorisée
    status = request.args.get("status", "").strip()
    if status in STATUSES:
        query = query.filter(Ticket.status == status)
    else:
        status = ""

    # Filtre sur la priorité, uniquement si la valeur est autorisée
    priority = request.args.get("priority", "").strip()
    if priority in PRIORITIES:
        query = query.filter(Ticket.priority == priority)
    else:
        priority = ""

    # Recherche simple sur le titre
    search = request.args.get("q", "").strip()
    if search:
        query = query.filter(Ticket.title.ilike(f"%{search}%"))

    query = query.order_by(Ticket.created_at.desc(), Ticket.id.desc())
    pagination = query.paginate(
        page=page,
        per_page=current_app.config["TICKETS_PER_PAGE"],
        error_out=False,
    )

    next_url = (
        _page_url(pagination.next_num) if pagination.has_next else None
    )
    prev_url = (
        _page_url(pagination.prev_num) if pagination.has_prev else None
    )

    return render_template(
        "tickets/list.html",
        tickets=pagination.items,
        pagination=pagination,
        next_url=next_url,
        prev_url=prev_url,
        statuses=STATUSES,
        priorities=PRIORITIES,
        filters={"q": search, "status": status, "priority": priority},
    )


@tickets_bp.route("/new", methods=["GET", "POST"])
@login_required
def create():
    """Création d'une demande par l'utilisateur connecté."""
    form = TicketForm()
    if form.validate_on_submit():
        ticket = Ticket(
            title=form.title.data.strip(),
            description=form.description.data.strip(),
            priority=form.priority.data,
            status=STATUS_PENDING,
            created_by_id=current_user.id,
        )
        db.session.add(ticket)
        db.session.flush()
        _log(
            "ticket_created",
            f"Création de la demande « {ticket.title} »",
            ticket,
        )
        db.session.commit()
        flash("Votre demande a été créée.", "success")
        return redirect(url_for("tickets.detail", ticket_id=ticket.id))

    return render_template("tickets/form.html", form=form, ticket=None)


@tickets_bp.route("/<int:ticket_id>")
@login_required
def detail(ticket_id):
    """Détail d'une demande : auteur, agent ou admin uniquement."""
    ticket = _get_ticket_or_404(ticket_id)
    if not can_view_ticket(current_user, ticket):
        abort(403)

    can_edit = can_edit_ticket(current_user, ticket)
    can_manage = can_change_status(current_user, ticket)
    can_delete = can_delete_ticket(current_user)

    status_form = TicketStatusForm(status=ticket.status)
    assign_form = TicketAssignForm(
        assigned_to=ticket.assigned_to_id or 0
    )
    delete_form = DeleteTicketForm()

    return render_template(
        "tickets/detail.html",
        ticket=ticket,
        can_edit=can_edit,
        can_manage=can_manage,
        can_delete=can_delete,
        status_form=status_form,
        assign_form=assign_form,
        delete_form=delete_form,
    )


@tickets_bp.route("/<int:ticket_id>/edit", methods=["GET", "POST"])
@login_required
def edit(ticket_id):
    """Modification du contenu : auteur de la demande ou admin."""
    ticket = _get_ticket_or_404(ticket_id)
    if not can_edit_ticket(current_user, ticket):
        abort(403)

    form = TicketForm(obj=ticket)
    if form.validate_on_submit():
        ticket.title = form.title.data.strip()
        ticket.description = form.description.data.strip()
        ticket.priority = form.priority.data
        _log(
            "ticket_updated",
            f"Modification de la demande « {ticket.title} »",
            ticket,
        )
        db.session.commit()
        flash("La demande a été mise à jour.", "success")
        return redirect(url_for("tickets.detail", ticket_id=ticket.id))

    return render_template("tickets/form.html", form=form, ticket=ticket)


@tickets_bp.route("/<int:ticket_id>/status", methods=["POST"])
@login_required
def change_status(ticket_id):
    """Changement de statut : agent ou admin uniquement."""
    ticket = _get_ticket_or_404(ticket_id)
    if not can_change_status(current_user, ticket):
        abort(403)

    form = TicketStatusForm()
    if form.validate_on_submit():
        if ticket.status != form.status.data:
            ticket.status = form.status.data
            _log(
                "status_changed",
                f"Statut passé à « {ticket.status} »",
                ticket,
            )
            db.session.commit()
            flash("Le statut a été mis à jour.", "success")
        else:
            flash("Le statut est déjà celui demandé.", "info")
    else:
        flash("Statut invalide.", "danger")

    return redirect(url_for("tickets.detail", ticket_id=ticket.id))


@tickets_bp.route("/<int:ticket_id>/assign", methods=["POST"])
@login_required
def assign(ticket_id):
    """Affectation à un agent : agent ou admin uniquement."""
    ticket = _get_ticket_or_404(ticket_id)
    if not can_assign_ticket(current_user, ticket):
        abort(403)

    form = TicketAssignForm()
    if not form.validate_on_submit():
        flash("Agent invalide.", "danger")
        return redirect(url_for("tickets.detail", ticket_id=ticket.id))

    agent = None
    if form.assigned_to.data != 0:
        agent = db.session.get(User, form.assigned_to.data)
        # La cible doit exister et avoir le rôle agent
        if agent is None or agent.role != ROLE_AGENT:
            flash("Agent invalide.", "danger")
            return redirect(url_for("tickets.detail", ticket_id=ticket.id))

    ticket.assigned_to_id = agent.id if agent is not None else None
    if agent is None:
        _log("ticket_unassigned", "Demande désaffectée", ticket)
        flash("La demande n'est plus affectée.", "info")
    else:
        _log(
            "ticket_assigned",
            f"Affectation à {agent.username}",
            ticket,
        )
        flash(f"Demande affectée à {agent.username}.", "success")
    db.session.commit()

    return redirect(url_for("tickets.detail", ticket_id=ticket.id))


def _remove_attachment_files(ticket):
    """Supprime les fichiers des pièces jointes du dossier uploads."""
    upload_folder = current_app.config["UPLOAD_FOLDER"]
    for attachment in ticket.attachments:
        path = os.path.join(upload_folder, attachment.file_path)
        try:
            if os.path.isfile(path):
                os.remove(path)
        except OSError:
            # Un fichier absent ou verrouillé ne bloque pas la suppression
            pass


@tickets_bp.route("/<int:ticket_id>/delete", methods=["POST"])
@login_required
@roles_required(ROLE_ADMIN)
def delete(ticket_id):
    """Suppression d'une demande : admin uniquement."""
    ticket = _get_ticket_or_404(ticket_id)

    form = DeleteTicketForm()
    if not form.validate_on_submit():
        flash("Suppression refusée.", "danger")
        return redirect(url_for("tickets.detail", ticket_id=ticket.id))

    title = ticket.title
    _remove_attachment_files(ticket)
    db.session.delete(ticket)
    db.session.commit()
    flash(f"La demande « {title} » a été supprimée.", "success")
    return redirect(url_for("tickets.index"))
