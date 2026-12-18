"""Formulaires Flask-WTF de FlaskDesk."""

from app.forms.auth import (
    LoginForm,
    RegistrationForm,
    RequestResetForm,
    ResetPasswordForm,
)

__all__ = [
    "LoginForm",
    "RegistrationForm",
    "RequestResetForm",
    "ResetPasswordForm",
]
