"""Routes d'authentification de FlaskDesk (cf. ch.5, ch.10, w4)."""

from urllib.parse import urlsplit

from flask import Blueprint, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required, login_user, logout_user
from sqlalchemy.exc import IntegrityError

from app.email import send_password_reset_email
from app.extensions import db
from app.forms import (
    LoginForm,
    RegistrationForm,
    RequestResetForm,
    ResetPasswordForm,
)
from app.models import ROLE_USER, User

auth_bp = Blueprint("auth", __name__, url_prefix="/auth")


@auth_bp.route("/register", methods=["GET", "POST"])
def register():
    """Inscription d'un nouvel utilisateur (cf. ch.5.9, Listing 5.15)."""
    if current_user.is_authenticated:
        return redirect(url_for("dashboard.index"))

    form = RegistrationForm()
    if form.validate_on_submit():
        user = User(
            username=form.username.data.strip(),
            email=form.email.data.strip().lower(),
            role=ROLE_USER,
        )
        user.set_password(form.password.data)
        db.session.add(user)
        try:
            db.session.commit()
        except IntegrityError:
            # Cas limite : doublon détecté au niveau de la base
            db.session.rollback()
            flash(
                "Ce nom d'utilisateur ou cette adresse e-mail existe déjà.",
                "danger",
            )
            return render_template("auth/register.html", form=form)

        flash(
            "Votre compte a été créé. Vous pouvez maintenant vous connecter.",
            "success",
        )
        return redirect(url_for("auth.login"))

    return render_template("auth/register.html", form=form)


@auth_bp.route("/login", methods=["GET", "POST"])
def login():
    """Connexion par session Flask-Login (cf. ch.5.5, Listing 5.9)."""
    if current_user.is_authenticated:
        return redirect(url_for("dashboard.index"))

    form = LoginForm()
    if form.validate_on_submit():
        user = User.query.filter_by(
            username=form.username.data.strip()
        ).first()
        if user is None or not user.check_password(form.password.data):
            flash("Nom d'utilisateur ou mot de passe incorrect.", "danger")
            return redirect(url_for("auth.login"))

        if not user.is_active:
            flash("Ce compte est désactivé. Contactez un administrateur.", "warning")
            return redirect(url_for("auth.login"))

        login_user(user, remember=form.remember_me.data)

        # Redirection vers la page demandée (argument next), uniquement si
        # l'URL est relative (cf. ch.5.7).
        # Compatibilité : urllib.parse.urlsplit remplace werkzeug.urls.url_parse,
        # supprimé dans Werkzeug 3 (cf. README, écarts connus).
        next_page = request.args.get("next")
        if not next_page or urlsplit(next_page).netloc != "":
            next_page = url_for("dashboard.index")

        flash(f"Bonjour, {user.username} !", "success")
        return redirect(next_page)

    return render_template("auth/login.html", form=form)


@auth_bp.route("/logout")
@login_required
def logout():
    """Déconnexion : vide la session Flask-Login (cf. ch.5.6)."""
    logout_user()
    flash("Vous êtes déconnecté.", "info")
    return redirect(url_for("dashboard.index"))


@auth_bp.route("/reset_password_request", methods=["GET", "POST"])
def reset_password_request():
    """Demande d'envoi d'un lien de réinitialisation (cf. w4 §3.1)."""
    if current_user.is_authenticated:
        return redirect(url_for("dashboard.index"))

    form = RequestResetForm()
    if form.validate_on_submit():
        user = User.query.filter_by(
            email=form.email.data.strip().lower()
        ).first()
        if user is not None:
            send_password_reset_email(user)

        # Message identique même si l'e-mail est inconnu : évite de révéler
        # quelles adresses sont enregistrées (cf. w4 §3.1).
        flash(
            "Si cette adresse est enregistrée, un e-mail de réinitialisation "
            "a été envoyé. Vérifiez votre boîte de réception.",
            "info",
        )
        return redirect(url_for("auth.login"))

    return render_template("auth/reset_password_request.html", form=form)


@auth_bp.route("/reset_password/<token>", methods=["GET", "POST"])
def reset_password(token):
    """Réinitialisation du mot de passe à partir du jeton JWT (cf. ch.10.7)."""
    if current_user.is_authenticated:
        return redirect(url_for("dashboard.index"))

    user = User.verify_reset_password_token(token)
    if user is None:
        flash(
            "Le lien de réinitialisation est invalide ou expiré.",
            "warning",
        )
        return redirect(url_for("auth.reset_password_request"))

    form = ResetPasswordForm()
    if form.validate_on_submit():
        user.set_password(form.password.data)
        db.session.commit()
        flash(
            "Votre mot de passe a été réinitialisé. Vous pouvez vous connecter.",
            "success",
        )
        return redirect(url_for("auth.login"))

    return render_template("auth/reset_password.html", form=form)
