"""Modèle Attachment : pièce jointe d'un ticket (cf. TD3 Flask-Uploads)."""

from datetime import datetime, timezone

from app.extensions import db


def utcnow():
    """Horodatage UTC courant."""
    return datetime.now(timezone.utc)


class Attachment(db.Model):
    """Fichier joint à une demande."""

    __tablename__ = "attachments"

    id = db.Column(db.Integer, primary_key=True)

    # Nom d'origine fourni par l'utilisateur
    filename = db.Column(db.String(255), nullable=False)

    # Nom généré et unique sur le disque (jamais le nom d'origine)
    stored_filename = db.Column(db.String(255), nullable=False, unique=True)

    # Chemin relatif dans le dossier des uploads
    file_path = db.Column(db.String(500), nullable=False)

    # Taille en octets
    file_size = db.Column(db.Integer, default=0, nullable=False)

    uploaded_at = db.Column(
        db.DateTime(timezone=True), default=utcnow, nullable=False
    )

    ticket_id = db.Column(
        db.Integer,
        db.ForeignKey(
            "tickets.id", onupdate="CASCADE", ondelete="CASCADE"
        ),
        nullable=False,
        index=True,
    )

    uploaded_by_id = db.Column(
        db.Integer,
        db.ForeignKey(
            "users.id", onupdate="CASCADE", ondelete="SET NULL"
        ),
        nullable=True,
        index=True,
    )

    ticket = db.relationship("Ticket", back_populates="attachments")
    uploaded_by = db.relationship("User", back_populates="attachments")

    def __str__(self):
        return self.filename

    def __repr__(self):
        return f"<Attachment {self.id} {self.filename!r}>"
