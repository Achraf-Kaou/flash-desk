import os
from dotenv import load_dotenv

load_dotenv()


class Config:
    """Configuration principale de FlaskDesk."""

    SECRET_KEY = os.getenv("SECRET_KEY", "development-secret-key")

    # Configuration PostgreSQL
    SQLALCHEMY_DATABASE_URI = os.getenv("DATABASE_URL")

    SQLALCHEMY_TRACK_MODIFICATIONS = False

    # Configuration des fichiers
    UPLOAD_FOLDER = os.getenv("UPLOAD_FOLDER", "uploads")

    MAX_CONTENT_LENGTH = int(
        os.getenv("MAX_CONTENT_LENGTH", 10 * 1024 * 1024)
    )

    # Configuration des sessions
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"

    # Protection HTTPS activée en production uniquement
    SESSION_COOKIE_SECURE = False