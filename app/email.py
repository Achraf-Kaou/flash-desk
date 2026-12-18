"""Envoi d'e-mails asynchrone (cf. w4_Flask-mail §4 et ch.10.8)."""

from threading import Thread

from flask import current_app, render_template
from flask_mail import Message

from app.extensions import mail


def send_async_email(app, msg):
    """Envoie le message dans un contexte d'application dédié au thread.

    Un thread ne possède pas le contexte Flask de la requête : il faut donc
    recréer un contexte avec l'instance réelle de l'application
    (cf. ch.10.8 et ch.15.5 Listing 15.5).
    """
    with app.app_context():
        mail.send(msg)


def send_email(subject, sender, recipients, text_body, html_body):
    """Construit le message puis délègue l'envoi à un thread d'arrière-plan."""
    msg = Message(subject, sender=sender, recipients=recipients)
    msg.body = text_body
    msg.html = html_body
    # _get_current_object() extrait l'application réelle du proxy current_app
    app = current_app._get_current_object()
    Thread(target=send_async_email, args=(app, msg)).start()


def send_password_reset_email(user):
    """Envoie le lien de réinitialisation par e-mail (cf. w4 §3.3, ch.10.6).

    Le jeton JWT est généré par User.get_reset_password_token(). Les gabarits
    texte et HTML utilisent url_for(..., _external=True) pour produire une
    URL complète cliquable depuis un client de messagerie.
    """
    token = user.get_reset_password_token()
    send_email(
        "[FlaskDesk] Réinitialisation de votre mot de passe",
        sender=current_app.config["MAIL_DEFAULT_SENDER"],
        recipients=[user.email],
        text_body=render_template(
            "email/reset_password.txt", user=user, token=token
        ),
        html_body=render_template(
            "email/reset_password.html", user=user, token=token
        ),
    )
