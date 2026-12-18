"""Blueprint des pages d'erreur (cf. Mega-Tutorial ch.15.1)."""

from flask import Blueprint

errors_bp = Blueprint("errors", __name__)

# Import en bas de module pour enregistrer les handlers sur le blueprint
# sans dépendance circulaire (cf. ch.15.1).
from app.errors import handlers  # noqa: E402,F401
