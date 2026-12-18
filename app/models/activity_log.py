"""Modèle ActivityLog : historique des actions (cf. cahier Historique)."""

from datetime import datetime, timezone

from app.extensions import db


def utcnow():
    """Horodatage UTC courant."""
    return datetime.now(timezone.utc)


class ActivityLog(db.Model):
    """Action horodatée, éventuellement liée à un ticket et à un utilisateur.

    Sert d'« activité récente » au tableau de bord et d'historique par ticket.
    """

    __tablename__ = "activity_logs"

    id = db.Column(db.Integer, primary_key=True)

    action = db.Column(db.String(100), nullable=False)
    description = db.Column(db.Text, nullable=True)

    created_at = db.Column(
        db.DateTime(timezone=True), default=utcnow, nullable=False, index=True
    )

    # L'utilisateur peut être supprimé sans effacer l'historique
    user_id = db.Column(
        db.Integer,
        db.ForeignKey(
            "users.id", onupdate="CASCADE", ondelete="SET NULL"
        ),
        nullable=True,
        index=True,
    )

    # Le ticket supprimé emporte son historique
    ticket_id = db.Column(
        db.Integer,
        db.ForeignKey(
            "tickets.id", onupdate="CASCADE", ondelete="CASCADE"
        ),
        nullable=True,
        index=True,
    )

    user = db.relationship("User", back_populates="activity_logs")
    ticket = db.relationship("Ticket", back_populates="activity_logs")

    def __str__(self):
        return self.action

    def __repr__(self):
        return f"<ActivityLog {self.id} {self.action!r}>"
