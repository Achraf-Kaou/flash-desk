"""Modèle Comment : commentaire d'un ticket (cf. ch.4.4, modèle Post)."""

from datetime import datetime, timezone

from app.extensions import db


def utcnow():
    """Horodatage UTC courant."""
    return datetime.now(timezone.utc)


class Comment(db.Model):
    """Commentaire rédigé par un utilisateur sur une demande."""

    __tablename__ = "comments"

    id = db.Column(db.Integer, primary_key=True)

    content = db.Column(db.Text, nullable=False)

    created_at = db.Column(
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

    user_id = db.Column(
        db.Integer,
        db.ForeignKey(
            "users.id", onupdate="CASCADE", ondelete="CASCADE"
        ),
        nullable=False,
        index=True,
    )

    ticket = db.relationship("Ticket", back_populates="comments")
    author = db.relationship("User", back_populates="comments")

    def __str__(self):
        return f"{self.author}: {self.content[:40]}"

    def __repr__(self):
        return f"<Comment {self.id} ticket={self.ticket_id}>"
