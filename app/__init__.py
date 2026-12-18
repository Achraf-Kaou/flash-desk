"""Factory de l'application FlaskDesk (cf. Mega-Tutorial ch.15.3)."""

import logging
import os
from logging.handlers import RotatingFileHandler

from flask import Flask

from config import Config
from app.extensions import (
    babel,
    bootstrap,
    csrf,
    db,
    jwt,
    login_manager,
    mail,
    migrate,
)


def _configure_logging(app):
    """Journal fichier rotatif (cf. Mega-Tutorial ch.7.5, Listing 7.7).

    Activé uniquement hors mode debug (app.debug) et si LOG_TO_FILE est vrai.
    Le fichier est limité à 10 Ko avec 10 sauvegardes par défaut.
    """
    if app.debug or not app.config.get("LOG_TO_FILE", True):
        return
    log_file = app.config.get("LOG_FILE")
    if not log_file:
        return

    directory = os.path.dirname(log_file)
    if directory and not os.path.exists(directory):
        os.makedirs(directory, exist_ok=True)

    file_handler = RotatingFileHandler(
        log_file,
        maxBytes=app.config.get("LOG_MAX_BYTES", 10240),
        backupCount=app.config.get("LOG_BACKUP_COUNT", 10),
        encoding="utf-8",
    )
    file_handler.setFormatter(
        logging.Formatter(
            "%(asctime)s %(levelname)s: %(message)s "
            "[in %(pathname)s:%(lineno)d]"
        )
    )
    level = app.config.get("LOG_LEVEL", "INFO")
    file_handler.setLevel(level)
    app.logger.addHandler(file_handler)
    app.logger.setLevel(level)
    app.logger.info("Démarrage de FlaskDesk")


def create_app(config_class=Config):
    """Construit et configure une instance de l'application Flask."""
    app = Flask(__name__)
    app.config.from_object(config_class)
    _configure_logging(app)

    # Import des modèles pour qu'Alembic les détecte (cf. ch.4.2)
    from app import models  # noqa: F401
    from app.models import User

    # Rattachement des extensions via init_app (cf. ch.15.3)
    db.init_app(app)
    migrate.init_app(app, db)
    login_manager.init_app(app)
    csrf.init_app(app)
    jwt.init_app(app)
    # Réponses JSON des erreurs JWT et liste noire (cf. w3 API-REST)
    from app.api.jwt_handlers import register_jwt_handlers

    register_jwt_handlers(jwt)
    mail.init_app(app)
    bootstrap.init_app(app)
    babel.init_app(app)

    # Uploads Flask-Reuploaded pour les pièces jointes (cf. TD3-2026).
    from app.uploads import init_uploads

    init_uploads(app)

    # Interface d'administration réservée au rôle admin (cf. TD2).
    from app.admin.views import init_admin

    init_admin(app)

    # Chargeur de session Flask-Login (cf. ch.5.4).
    # db.session.get remplace Query.get(), obsolète (cf. README, écarts connus).
    @login_manager.user_loader
    def load_user(user_id):
        return db.session.get(User, int(user_id))

    # Enregistrement des blueprints (cf. ch.15.2)
    from app.auth.routes import auth_bp
    from app.dashboard.routes import dashboard_bp
    from app.tickets.routes import tickets_bp
    from app.api import api_bp
    from app.errors import errors_bp

    app.register_blueprint(auth_bp)
    app.register_blueprint(dashboard_bp)
    app.register_blueprint(tickets_bp)
    app.register_blueprint(api_bp, url_prefix="/api")
    # L'API JWT n'utilise pas les cookies de session : exemption CSRF
    # (cf. w3_Sécurité avec Flask ; la protection reste active sur le web).
    csrf.exempt(api_bp)
    app.register_blueprint(errors_bp)

    return app
