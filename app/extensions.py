"""Extensions Flask de FlaskDesk.

Les instances sont créées ici sans application, puis rattachées dans la
factory via init_app() (cf. Mega-Tutorial ch.15.3).
"""

from flask_babel import Babel
from flask_bootstrap import Bootstrap
from flask_jwt_extended import JWTManager
from flask_login import LoginManager
from flask_mail import Mail
from flask_migrate import Migrate
from flask_sqlalchemy import SQLAlchemy
from flask_wtf.csrf import CSRFProtect

# ORM et migrations (cf. ch.4.2 et ch.4.3)
db = SQLAlchemy()
migrate = Migrate()

# Sessions web et protection CSRF (cf. ch.5, w3_Sécurité avec Flask)
login_manager = LoginManager()
csrf = CSRFProtect()

# API REST sécurisée par JWT (cf. w3_Sécuriser les API-REST)
jwt = JWTManager()

# E-mails (cf. w4_Flask-mail / ch.10)
mail = Mail()

# Interface Bootstrap 3 (cf. ch.11) et traductions (cf. TD2)
bootstrap = Bootstrap()
babel = Babel()

# Interface d'administration Flask-Admin (cf. TD2) : l'instance Admin et ses
# vues sont créées par application dans app.admin.views.init_admin().

# Configuration Flask-Login (cf. ch.5.7)
login_manager.login_view = "auth.login"
login_manager.login_message = "Veuillez vous connecter pour accéder à cette page."
login_manager.login_message_category = "warning"
