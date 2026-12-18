from app.extensions import db


class Role(db.Model):
    """Représente un rôle attribuable à un utilisateur."""

    __tablename__ = "roles"

    id = db.Column(db.Integer, primary_key=True)

    name = db.Column(
        db.String(50),
        unique=True,
        nullable=False
    )

    description = db.Column(db.String(255))

    # Relation Many-to-Many avec User
    users = db.relationship(
        "User",
        secondary="user_roles",
        back_populates="roles"
    )

    def __repr__(self):
        return f"<Role {self.name}>"