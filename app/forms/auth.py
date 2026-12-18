"""Formulaires d'authentification (cf. Mega-Tutorial ch.3 et ch.5.9)."""

from flask_wtf import FlaskForm
from wtforms import BooleanField, PasswordField, StringField, SubmitField
from wtforms.validators import (
    DataRequired,
    Email,
    EqualTo,
    Length,
    ValidationError,
)

from app.models import User


class LoginForm(FlaskForm):
    """Formulaire de connexion (cf. ch.3.3)."""

    username = StringField(
        "Nom d'utilisateur",
        validators=[DataRequired(), Length(min=3, max=80)],
    )
    password = PasswordField(
        "Mot de passe", validators=[DataRequired()]
    )
    remember_me = BooleanField("Se souvenir de moi")
    submit = SubmitField("Se connecter")


class RegistrationForm(FlaskForm):
    """Formulaire d'inscription (cf. ch.5.9, Listing 5.12)."""

    username = StringField(
        "Nom d'utilisateur",
        validators=[DataRequired(), Length(min=3, max=80)],
    )
    email = StringField(
        "Adresse e-mail",
        validators=[DataRequired(), Email(), Length(max=120)],
    )
    password = PasswordField(
        "Mot de passe",
        validators=[DataRequired(), Length(min=8, max=128)],
    )
    password2 = PasswordField(
        "Confirmer le mot de passe",
        validators=[DataRequired(), EqualTo("password")],
    )
    submit = SubmitField("S'inscrire")

    def validate_username(self, username):
        """Refuse un nom d'utilisateur déjà pris (cf. ch.5.9)."""
        user = User.query.filter_by(username=username.data.strip()).first()
        if user is not None:
            raise ValidationError("Ce nom d'utilisateur est déjà utilisé.")

    def validate_email(self, email):
        """Refuse une adresse e-mail déjà enregistrée."""
        user = User.query.filter_by(email=email.data.strip().lower()).first()
        if user is not None:
            raise ValidationError("Cette adresse e-mail est déjà utilisée.")


class RequestResetForm(FlaskForm):
    """Demande de réinitialisation du mot de passe (cf. ch.10.4)."""

    email = StringField(
        "Adresse e-mail",
        validators=[DataRequired(), Email(), Length(max=120)],
    )
    submit = SubmitField("Réinitialiser le mot de passe")


class ResetPasswordForm(FlaskForm):
    """Saisie du nouveau mot de passe (cf. ch.10.7, Listing 10.12)."""

    password = PasswordField(
        "Nouveau mot de passe",
        validators=[DataRequired(), Length(min=8, max=128)],
    )
    password2 = PasswordField(
        "Confirmer le mot de passe",
        validators=[DataRequired(), EqualTo("password")],
    )
    submit = SubmitField("Enregistrer le nouveau mot de passe")
