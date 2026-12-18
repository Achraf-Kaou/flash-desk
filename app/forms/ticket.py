"""Formulaires des demandes (tickets) (cf. Mega-Tutorial ch.3, ch.11)."""

from flask_wtf import FlaskForm
from flask_wtf.file import FileField, FileRequired
from wtforms import (
    SelectField,
    StringField,
    SubmitField,
    TextAreaField,
)
from wtforms.validators import DataRequired, Length, Optional

from app.models import (
    PRIORITIES,
    STATUSES,
    ROLE_AGENT,
    User,
)

# Choix constant : liste des statuts et priorités métier
STATUS_CHOICES = [(status, status) for status in STATUSES]
PRIORITY_CHOICES = [(priority, priority) for priority in PRIORITIES]

# Valeur 0 = aucune affectation (la colonne assigned_to_id est nullable)
UNASSIGNED_CHOICE = (0, "Non affectée")


class TicketForm(FlaskForm):
    """Création et modification du contenu d'une demande."""

    title = StringField(
        "Titre",
        validators=[DataRequired(), Length(min=3, max=150)],
    )
    description = TextAreaField(
        "Description", validators=[DataRequired(), Length(min=5)]
    )
    priority = SelectField(
        "Priorité", choices=PRIORITY_CHOICES, validators=[DataRequired()]
    )
    submit = SubmitField("Enregistrer")


class TicketStatusForm(FlaskForm):
    """Changement de statut, réservé aux agents et aux admins."""

    status = SelectField(
        "Statut", choices=STATUS_CHOICES, validators=[DataRequired()]
    )
    submit = SubmitField("Changer le statut")


class TicketAssignForm(FlaskForm):
    """Affectation à un agent, réservée aux agents et aux admins."""

    assigned_to = SelectField(
        "Agent responsable",
        coerce=int,
        validators=[Optional()],
        default=0,
    )
    submit = SubmitField("Affecter")

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # Seuls les comptes ayant le rôle agent peuvent être affectés
        agents = (
            User.query.filter_by(role=ROLE_AGENT, is_active=True)
            .order_by(User.username)
            .all()
        )
        self.assigned_to.choices = [UNASSIGNED_CHOICE] + [
            (agent.id, agent.username) for agent in agents
        ]


class DeleteTicketForm(FlaskForm):
    """Confirmation de suppression d'une demande (admin uniquement)."""

    submit = SubmitField("Supprimer")


class UploadAttachmentForm(FlaskForm):
    """Dépôt d'une pièce jointe (cf. TD3-2026 : input type file)."""

    file = FileField(
        "Fichier", validators=[FileRequired("Choisissez un fichier.")]
    )
    submit = SubmitField("Téléverser")


class DeleteAttachmentForm(FlaskForm):
    """Confirmation de suppression d'une pièce jointe."""

    submit = SubmitField("Supprimer")
