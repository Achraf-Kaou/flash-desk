"""Formulaires Flask-WTF de FlaskDesk."""

from app.forms.auth import (
    LoginForm,
    RegistrationForm,
    RequestResetForm,
    ResetPasswordForm,
)
from app.forms.ticket import (
    DeleteTicketForm,
    TicketAssignForm,
    TicketForm,
    TicketStatusForm,
)

__all__ = [
    "LoginForm",
    "RegistrationForm",
    "RequestResetForm",
    "ResetPasswordForm",
    "TicketForm",
    "TicketStatusForm",
    "TicketAssignForm",
    "DeleteTicketForm",
]
