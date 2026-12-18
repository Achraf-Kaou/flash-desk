from flask_sqlalchemy import SQLAlchemy
from flask_migrate import Migrate
from flask_login import LoginManager
from flask_wtf.csrf import CSRFProtect
from flask_bcrypt import Bcrypt
from flask_admin import Admin

# ORM
db = SQLAlchemy()

# Migrations de base de données
migrate = Migrate()

# Authentification et sessions
login_manager = LoginManager()

# Protection CSRF
csrf = CSRFProtect()

# Hachage des mots de passe
bcrypt = Bcrypt()

# Interface d'administration
admin = Admin(name="FlaskDesk Admin", template_mode="bootstrap4")