"""Formulaires Flask-WTF de FlaskDesk."""

from app.forms.auth import (
    LoginForm,
    RegistrationForm,
    RequestResetForm,
    ResetPasswordForm,
)
from app.forms.ticket import (
    DeleteAttachmentForm,
    DeleteTicketForm,
    TicketAssignForm,
    TicketForm,
    TicketStatusForm,
    UploadAttachmentForm,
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
    "UploadAttachmentForm",
    "DeleteAttachmentForm",
]
