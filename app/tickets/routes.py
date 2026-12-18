"""Routes des demandes (tickets) de FlaskDesk.

Phase 4 : consultation d'une demande avec contrôle de propriété et de rôle
(cf. Mega-Tutorial ch.23.7, app/permissions.py). Le CRUD complet est prévu
à la phase 5.
"""

from flask import Blueprint, abort, render_template
from flask_login import current_user, login_required

from app.extensions import db
from app.models import Ticket
from app.permissions import can_view_ticket

tickets_bp = Blueprint("tickets", __name__, url_prefix="/tickets")


@tickets_bp.route("/<int:ticket_id>")
@login_required
def detail(ticket_id):
    """Détail d'une demande : auteur, agent ou admin uniquement."""
    ticket = db.session.get(Ticket, ticket_id)
    if ticket is None:
        abort(404)
    if not can_view_ticket(current_user, ticket):
        abort(403)
    return render_template("tickets/detail.html", ticket=ticket)
