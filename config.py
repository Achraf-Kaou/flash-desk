"""Configuration de FlaskDesk (cf. Mega-Tutorial ch.15.5 et ch.4.3)."""

import os
from datetime import timedelta

from dotenv import load_dotenv

# Répertoire racine du projet
basedir = os.path.abspath(os.path.dirname(__file__))

# Charge les variables du fichier .env (hors dépôt git)
load_dotenv(os.path.join(basedir, ".env"))


def _as_bool(value, default=False):
    """Convertit une variable d'environnement texte en booléen."""
    if value is None:
        return default
    return value.strip().lower() in ("1", "true", "yes", "on")


class Config:
    """Configuration principale de FlaskDesk."""

    # --- Sécurité générale ---
    SECRET_KEY = os.getenv("SECRET_KEY", "dev-secret-key-a-remplacer")

    # --- Base de données MySQL + PyMySQL (cf. TD1, w2, ch.19) ---
    SQLALCHEMY_DATABASE_URI = os.getenv(
        "DATABASE_URL",
        "mysql+pymysql://flaskdesk_user:flaskdesk_password@localhost:3306/flaskdesk",
    )
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    SQLALCHEMY_ENGINE_OPTIONS = {"pool_pre_ping": True}

    # --- Uploads (cf. TD3 Flask-Uploads) ---
    UPLOAD_FOLDER = os.getenv(
        "UPLOAD_FOLDER", os.path.join(basedir, "uploads")
    )
    if not os.path.isabs(UPLOAD_FOLDER):
        UPLOAD_FOLDER = os.path.join(basedir, UPLOAD_FOLDER)
    MAX_CONTENT_LENGTH = int(
        os.getenv("MAX_CONTENT_LENGTH", 10 * 1024 * 1024)
    )

    # --- Cookies de session (cf. w3_Sécurité avec Flask) ---
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"
    # Passer à True derrière HTTPS en production (ch.17, ch.19)
    SESSION_COOKIE_SECURE = _as_bool(os.getenv("SESSION_COOKIE_SECURE"), False)

    # --- JWT pour l'API REST (cf. w3_Sécuriser les API-REST) ---
    JWT_SECRET_KEY = os.getenv("JWT_SECRET_KEY", SECRET_KEY)
    JWT_ACCESS_TOKEN_EXPIRES = timedelta(
        minutes=int(os.getenv("JWT_ACCESS_TOKEN_EXPIRES_MINUTES", 15))
    )
    JWT_REFRESH_TOKEN_EXPIRES = timedelta(
        days=int(os.getenv("JWT_REFRESH_TOKEN_EXPIRES_DAYS", 30))
    )
    JWT_TOKEN_LOCATION = ["headers"]
    # Liste noire des jetons révoqués (cf. w3 API-REST §3)
    JWT_BLOCKLIST_ENABLED = True
    JWT_ERROR_MESSAGE_KEY = "message"

    # --- E-mail (cf. w4_Flask-mail / Mega-Tutorial ch.10) ---
    MAIL_SERVER = os.getenv("MAIL_SERVER", "localhost")
    MAIL_PORT = int(os.getenv("MAIL_PORT", 25))
    MAIL_USE_TLS = _as_bool(os.getenv("MAIL_USE_TLS"), False)
    MAIL_USERNAME = os.getenv("MAIL_USERNAME") or None
    MAIL_PASSWORD = os.getenv("MAIL_PASSWORD") or None
    MAIL_DEFAULT_SENDER = os.getenv(
        "MAIL_DEFAULT_SENDER", "no-reply@flaskdesk.local"
    )
    ADMINS = [
        a.strip()
        for a in os.getenv("ADMINS", "admin@flaskdesk.local").split(",")
        if a.strip()
    ]

    # --- Langue par défaut (cf. TD2 / w3_bd_Optimisation_Interface) ---
    BABEL_DEFAULT_LOCALE = "fr"
    BABEL_DEFAULT_TIMEZONE = "Europe/Paris"

    # --- Comptes de démonstration (seed.py) ---
    SEED_PASSWORD = os.getenv("SEED_PASSWORD", "flaskdesk123")

    # --- Pagination des demandes (cf. Mega-Tutorial ch.9.4, Listing 9.10) ---
    TICKETS_PER_PAGE = int(os.getenv("TICKETS_PER_PAGE", 10))

    # --- Journaux (cf. Mega-Tutorial ch.7.5, Listing 7.7) ---
    LOG_TO_FILE = _as_bool(os.getenv("LOG_TO_FILE"), True)
    LOG_FILE = os.getenv(
        "LOG_FILE", os.path.join(basedir, "logs", "flaskdesk.log")
    )
    if not os.path.isabs(LOG_FILE):
        LOG_FILE = os.path.join(basedir, LOG_FILE)
    LOG_LEVEL = os.getenv("LOG_LEVEL", "INFO")
    LOG_MAX_BYTES = int(os.getenv("LOG_MAX_BYTES", 10240))
    LOG_BACKUP_COUNT = int(os.getenv("LOG_BACKUP_COUNT", 10))


class TestConfig(Config):
    """Configuration utilisée par les tests unittest (cf. ch.15.4)."""

    TESTING = True
    WTF_CSRF_ENABLED = False
    SQLALCHEMY_DATABASE_URI = "sqlite:///:memory:"
    # Les tests n'envoient pas d'e-mails réels : ils sont capturés en mémoire
    MAIL_SUPPRESS_SEND = True
    MAIL_BACKEND = "locmem"
    # Les tests n'écrivent pas dans le fichier de journal du projet
    LOG_TO_FILE = False
