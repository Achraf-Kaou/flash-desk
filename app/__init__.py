from flask import Flask

from config import Config

from app.extensions import (
    db,
    migrate,
    login_manager,
    csrf,
    bcrypt,
    admin
)


def create_app(config_class=Config):
    """
    Factory permettant de créer et configurer l'application Flask.
    """
    from app import models
    from app.models import User

    @login_manager.user_loader
    def load_user(user_id):
        return db.session.get(User, int(user_id))
    app = Flask(__name__)

    # Chargement de la configuration
    app.config.from_object(config_class)

    # Initialisation des extensions
    db.init_app(app)
    migrate.init_app(app, db)
    login_manager.init_app(app)
    csrf.init_app(app)
    bcrypt.init_app(app)
    admin.init_app(app)

    # Configuration Flask-Login
    login_manager.login_view = "auth.login"
    login_manager.login_message = "Veuillez vous connecter."
    login_manager.login_message_category = "warning"

    # Enregistrement des Blueprints
    from app.auth.routes import auth_bp
    from app.dashboard.routes import dashboard_bp
    from app.api.routes import api_bp

    app.register_blueprint(auth_bp)
    app.register_blueprint(dashboard_bp)
    app.register_blueprint(api_bp, url_prefix="/api")

    return app