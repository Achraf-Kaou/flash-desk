"""Statistiques du tableau de bord FlaskDesk (phase 9).

Sources :
- presentation_groupement_sqlalchemy.pptx : clause group_by, func.count,
  alias .label(), règle d'or SQL (toute colonne non agrégée de query()
  figure dans group_by()), tri décroissant, cas vide géré dans Jinja2 ;
- Examen_CD.pdf : requêtes d'agrégation SQLAlchemy ;
- Mini-projet.pdf : tableau de bord avec statistiques et états.

Périmètre : les demandes visibles suivent app/permissions.py (user = ses
demandes, agent et admin = toutes). L'activité récente est filtrée pour un
utilisateur ; la répartition des utilisateurs est réservée à l'admin.
"""

from sqlalchemy import func

from app.extensions import db
from app.models import (
    PRIORITIES,
    ROLES,
    STATUSES,
    ActivityLog,
    Ticket,
    User,
)
from app.models.user import ROLE_ADMIN, ROLE_AGENT
from app.permissions import visible_tickets_query

# Nombre d'entrées de l'« activité récente » affichées au tableau de bord
RECENT_ACTIVITY_LIMIT = 5


def _share(total, part):
    """Pourcentage entier d'une part dans un total (0 si total nul)."""
    if not total:
        return 0
    return round(part * 100 / total)


def count_by_status(user):
    """Demandes par statut : GROUP BY Ticket.status (règle d'or SQL).

    Seules la colonne groupée (Ticket.status) et l'agrégat
    func.count(Ticket.id).label('total') figurent dans SELECT. Les statuts
    sans demande sont renvoyés avec un total nul pour un affichage stable.
    """
    query = visible_tickets_query(
        db.session.query(
            Ticket.status,
            func.count(Ticket.id).label("total"),
        ),
        user,
    )
    rows = query.group_by(Ticket.status).all()
    counts = {status: total for status, total in rows}
    return [
        {"status": status, "total": counts.get(status, 0)}
        for status in STATUSES
    ]


def count_by_priority(user):
    """Demandes par priorité : GROUP BY Ticket.priority."""
    query = visible_tickets_query(
        db.session.query(
            Ticket.priority,
            func.count(Ticket.id).label("total"),
        ),
        user,
    )
    rows = query.group_by(Ticket.priority).all()
    counts = {priority: total for priority, total in rows}
    return [
        {"priority": priority, "total": counts.get(priority, 0)}
        for priority in PRIORITIES
    ]


def count_users_by_role():
    """Utilisateurs par rôle : GROUP BY User.role (admin uniquement)."""
    rows = (
        db.session.query(
            User.role,
            func.count(User.id).label("total"),
        )
        .group_by(User.role)
        .all()
    )
    counts = {role: total for role, total in rows}
    return [
        {"role": role, "total": counts.get(role, 0)}
        for role in ROLES
    ]


def recent_activity(user):
    """Dernières actions : toutes pour agent/admin, les siennes pour user."""
    query = db.session.query(ActivityLog)
    if user.role not in (ROLE_ADMIN, ROLE_AGENT):
        query = query.filter(ActivityLog.user_id == user.id)
    return (
        query.order_by(
            ActivityLog.created_at.desc(), ActivityLog.id.desc()
        )
        .limit(RECENT_ACTIVITY_LIMIT)
        .all()
    )


def dashboard_data(user):
    """Données complètes du tableau de bord pour l'utilisateur connecté."""
    total_tickets = visible_tickets_query(
        db.session.query(Ticket), user
    ).count()

    status_rows = count_by_status(user)
    for row in status_rows:
        row["share"] = _share(total_tickets, row["total"])

    priority_rows = count_by_priority(user)
    for row in priority_rows:
        row["share"] = _share(total_tickets, row["total"])

    data = {
        "total_tickets": total_tickets,
        "by_status": {row["status"]: row["total"] for row in status_rows},
        "by_priority": {
            row["priority"]: row["total"] for row in priority_rows
        },
        "status_rows": status_rows,
        "priority_rows": priority_rows,
        "recent_activity": recent_activity(user),
        "role_rows": None,
        "total_users": None,
    }

    if user.role == ROLE_ADMIN:
        role_rows = count_users_by_role()
        total_users = sum(row["total"] for row in role_rows)
        for row in role_rows:
            row["share"] = _share(total_users, row["total"])
        data["role_rows"] = role_rows
        data["total_users"] = total_users

    return data
