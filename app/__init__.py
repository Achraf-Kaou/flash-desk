"""Factory de l'application FlaskDesk (cf. Mega-Tutorial ch.15.3)."""

from flask import Flask

from config import Config
from app.extensions import (
    admin as admin_extension,
    babel,
    bootstrap,
    csrf,
    db,
    jwt,
    login_manager,
    mail,
    migrate,
)


def create_app(config_class=Config):
    """Construit et configure une instance de l'application Flask."""
    app = Flask(__name__)
    app.config.from_object(config_class)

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
    from app.admin.views import SecureAdminIndexView

    admin_extension.init_app(app, index_view=SecureAdminIndexView())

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
