"""Routes du tableau de bord FlaskDesk (phase 9).

Le visiteur non connecté voit une page d'accueil sans statistiques.
L'utilisateur connecté voit le tableau de bord calculé par des requêtes
d'agrégation SQL (cf. app/dashboard/stats.py et
presentation_groupement_sqlalchemy.pptx).
"""

from flask import Blueprint, render_template
from flask_login import current_user

from app.dashboard.stats import dashboard_data

dashboard_bp = Blueprint("dashboard", __name__)


@dashboard_bp.route("/")
def index():
    """Page d'accueil : présentation ou tableau de bord statistique."""
    stats = None
    if current_user.is_authenticated:
        stats = dashboard_data(current_user)
    return render_template("dashboard/index.html", stats=stats)
