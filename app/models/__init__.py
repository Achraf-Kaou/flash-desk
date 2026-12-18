"""Modèles SQLAlchemy de FlaskDesk."""

from app.models.user import (
    ROLE_ADMIN,
    ROLE_AGENT,
    ROLE_USER,
    ROLES,
    User,
)
from app.models.ticket import (
    PRIORITIES,
    PRIORITY_HIGH,
    PRIORITY_LOW,
    PRIORITY_MEDIUM,
    STATUS_IN_PROGRESS,
    STATUS_PENDING,
    STATUS_REJECTED,
    STATUS_RESOLVED,
    STATUSES,
    Ticket,
)
from app.models.attachment import Attachment
from app.models.comment import Comment
from app.models.activity_log import ActivityLog

__all__ = [
    "User",
    "Ticket",
    "Attachment",
    "Comment",
    "ActivityLog",
    "ROLE_ADMIN",
    "ROLE_AGENT",
    "ROLE_USER",
    "ROLES",
    "STATUS_PENDING",
    "STATUS_IN_PROGRESS",
    "STATUS_RESOLVED",
    "STATUS_REJECTED",
    "STATUSES",
    "PRIORITY_LOW",
    "PRIORITY_MEDIUM",
    "PRIORITY_HIGH",
    "PRIORITIES",
]
