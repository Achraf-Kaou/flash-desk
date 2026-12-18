"""Décorateurs de contrôle d'accès de FlaskDesk.

`roles_required` s'appuie sur `@login_required` de Flask-Login
(cf. Mega-Tutorial ch.5.7) puis renvoie une erreur 403 si le rôle de
l'utilisateur connecté n'est pas autorisé (cf. ch.23.7 : « I return a 403
error response, which indicates that the client does not have permission
to carry out the requested operation »).
"""

from functools import wraps

from flask import abort
from flask_login import current_user, login_required


def roles_required(*roles):
    """Restreint une vue aux utilisateurs connectés ayant un des rôles.

    - Utilisateur non connecté : redirection vers la page de connexion
      (comportement de @login_required, cf. ch.5.7).
    - Utilisateur connecté sans le rôle requis : HTTP 403 (cf. ch.23.7).

    Usage : @roles_required(ROLE_ADMIN, ROLE_AGENT)
    """
    if not roles:
        raise ValueError("roles_required attend au moins un rôle.")

    def decorator(view):
        @login_required
        @wraps(view)
        def wrapped(*args, **kwargs):
            if current_user.role not in roles:
                abort(403)
            return view(*args, **kwargs)

        return wrapped

    return decorator
