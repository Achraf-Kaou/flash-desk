"""Modèle Ticket de FlaskDesk (cf. TD2, ch.4.4 et ch.21)."""

from datetime import datetime, timezone

from app.extensions import db

# Statuts autorisés d'une demande (cf. cahier des charges)
STATUS_PENDING = "En attente"
STATUS_IN_PROGRESS = "En cours"
STATUS_RESOLVED = "Résolue"
STATUS_REJECTED = "Refusée"
STATUSES = (STATUS_PENDING, STATUS_IN_PROGRESS, STATUS_RESOLVED, STATUS_REJECTED)

# Priorités autorisées
PRIORITY_LOW = "Basse"
PRIORITY_MEDIUM = "Moyenne"
PRIORITY_HIGH = "Haute"
PRIORITIES = (PRIORITY_LOW, PRIORITY_MEDIUM, PRIORITY_HIGH)


def utcnow():
    """Horodatage UTC courant."""
    return datetime.now(timezone.utc)


class Ticket(db.Model):
    """Demande créée par un utilisateur et traitée par un agent."""

    __tablename__ = "tickets"

    id = db.Column(db.Integer, primary_key=True)

    title = db.Column(db.String(150), nullable=False)
    description = db.Column(db.Text, nullable=False)

    status = db.Column(
        db.String(30), default=STATUS_PENDING, nullable=False, index=True
    )
    priority = db.Column(
        db.String(20), default=PRIORITY_MEDIUM, nullable=False
    )

    created_at = db.Column(
        db.DateTime(timezone=True), default=utcnow, nullable=False
    )
    updated_at = db.Column(
        db.DateTime(timezone=True),
        default=utcnow,
        onupdate=utcnow,
        nullable=False,
    )

    # Auteur de la demande (cf. TD2 : clé étrangère avec onupdate/ondelete)
    created_by_id = db.Column(
        db.Integer,
        db.ForeignKey(
            "users.id", onupdate="CASCADE", ondelete="CASCADE"
        ),
        nullable=False,
        index=True,
    )

    # Agent responsable, facultatif (nullable). Si l'agent est supprimé,
    # la demande est conservée et désaffectée (SET NULL).
    assigned_to_id = db.Column(
        db.Integer,
        db.ForeignKey(
            "users.id", onupdate="CASCADE", ondelete="SET NULL"
        ),
        nullable=True,
        index=True,
    )

    # Deux clés étrangères vers User : foreign_keys explicite (cf. ch.21
    # Listing 21.2, modèle Message)
    creator = db.relationship(
        "User",
        foreign_keys=[created_by_id],
        back_populates="created_tickets",
    )
    agent = db.relationship(
        "User",
        foreign_keys=[assigned_to_id],
        back_populates="assigned_tickets",
    )

    # Pièces jointes et commentaires supprimés avec la demande
    attachments = db.relationship(
        "Attachment",
        back_populates="ticket",
        cascade="all, delete-orphan",
    )
    comments = db.relationship(
        "Comment",
        back_populates="ticket",
        cascade="all, delete-orphan",
    )
    activity_logs = db.relationship(
        "ActivityLog",
        back_populates="ticket",
        cascade="all, delete-orphan",
    )

    def __str__(self):
        return self.title

    def __repr__(self):
        return f"<Ticket {self.id} {self.title!r} [{self.status}]>"
