"""Jeu de données de démonstration pour FlaskDesk (données fictives).

Usage : python seed.py  (après flask --app run.py db upgrade)
Le script est idempotent : il ne recrée pas les enregistrements existants.
"""

from app import create_app
from app.extensions import db
from app.models import (
    ROLE_ADMIN,
    ROLE_AGENT,
    ROLE_USER,
    ActivityLog,
    Comment,
    Ticket,
    User,
)
from app.models.ticket import (
    PRIORITY_HIGH,
    PRIORITY_LOW,
    PRIORITY_MEDIUM,
    STATUS_IN_PROGRESS,
    STATUS_PENDING,
    STATUS_REJECTED,
    STATUS_RESOLVED,
)


def get_or_create_user(username, email, role, password):
    """Retourne l'utilisateur existant ou le crée avec un mot de passe haché."""
    user = User.query.filter_by(username=username).first()
    if user is None:
        user = User(username=username, email=email, role=role, is_active=True)
        user.set_password(password)
        db.session.add(user)
        db.session.flush()
    return user


def get_or_create_ticket(title, description, status, priority, creator):
    """Retourne le ticket existant ou le crée."""
    ticket = Ticket.query.filter_by(title=title).first()
    if ticket is None:
        ticket = Ticket(
            title=title,
            description=description,
            status=status,
            priority=priority,
            created_by_id=creator.id,
        )
        db.session.add(ticket)
        db.session.flush()
    return ticket


def run_seed():
    """Crée les comptes, demandes, commentaires et activités de démo."""
    app = create_app()
    password = app.config["SEED_PASSWORD"]

    with app.app_context():
        # --- Utilisateurs fictifs ---
        admin = get_or_create_user(
            "admin", "admin@flaskdesk.local", ROLE_ADMIN, password
        )
        agent_nadia = get_or_create_user(
            "agent_nadia", "agent.nadia@flaskdesk.local", ROLE_AGENT, password
        )
        agent_youssef = get_or_create_user(
            "agent_youssef", "agent.youssef@flaskdesk.local", ROLE_AGENT, password
        )
        user_karim = get_or_create_user(
            "user_karim", "user.karim@flaskdesk.local", ROLE_USER, password
        )
        user_salma = get_or_create_user(
            "user_salma", "user.salma@flaskdesk.local", ROLE_USER, password
        )

        # --- Demandes de démonstration ---
        tickets_data = [
            (
                "Accès au dossier partagé",
                "Besoin d'un accès en lecture au dossier partagé de l'équipe.",
                STATUS_RESOLVED,
                PRIORITY_MEDIUM,
                user_karim,
                agent_nadia,
            ),
            (
                "Imprimante hors service",
                "L'imprimante du deuxième étage n'imprime plus.",
                STATUS_IN_PROGRESS,
                PRIORITY_HIGH,
                user_salma,
                agent_nadia,
            ),
            (
                "Demande de congé annuel",
                "Demande de congé pour la dernière semaine du mois.",
                STATUS_PENDING,
                PRIORITY_LOW,
                user_karim,
                None,
            ),
            (
                "Mise à jour du logiciel de comptabilité",
                "Le logiciel demande une mise à jour de version.",
                STATUS_PENDING,
                PRIORITY_MEDIUM,
                user_salma,
                None,
            ),
            (
                "Remplacement du badge",
                "Badge d'accès perdu, demande d'un nouveau badge.",
                STATUS_REJECTED,
                PRIORITY_LOW,
                user_salma,
                agent_youssef,
            ),
            (
                "Erreur sur la fiche de paie",
                "Le montant des heures supplémentaires semble incorrect.",
                STATUS_IN_PROGRESS,
                PRIORITY_HIGH,
                user_karim,
                agent_youssef,
            ),
        ]

        created_tickets = []
        for title, description, status, priority, creator, agent in tickets_data:
            ticket = get_or_create_ticket(
                title, description, status, priority, creator
            )
            ticket.assigned_to_id = agent.id if agent else None
            created_tickets.append(ticket)

        db.session.flush()

        # --- Commentaires ---
        first_ticket = created_tickets[0]
        if not first_ticket.comments:
            db.session.add(
                Comment(
                    content="Accès accordé après validation du responsable.",
                    ticket_id=first_ticket.id,
                    user_id=agent_nadia.id,
                )
            )

        # --- Activité récente (historique) ---
        if ActivityLog.query.count() == 0:
            db.session.add_all(
                [
                    ActivityLog(
                        action="ticket_created",
                        description="Création de la demande « Accès au dossier partagé »",
                        user_id=user_karim.id,
                        ticket_id=first_ticket.id,
                    ),
                    ActivityLog(
                        action="ticket_assigned",
                        description="Affectation à agent_nadia",
                        user_id=admin.id,
                        ticket_id=first_ticket.id,
                    ),
                    ActivityLog(
                        action="status_changed",
                        description="Statut passé à « Résolue »",
                        user_id=agent_nadia.id,
                        ticket_id=first_ticket.id,
                    ),
                ]
            )

        db.session.commit()
        print(
            f"Seed terminé : {User.query.count()} utilisateurs, "
            f"{Ticket.query.count()} demandes."
        )


if __name__ == "__main__":
    run_seed()
