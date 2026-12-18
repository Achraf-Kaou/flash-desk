"""Configuration des uploads Flask-Reuploaded (cf. TD3-2026, w3.txt).

Flask-Reuploaded remplace Flask-Uploads avec la même API (cf. README,
écarts connus). L'ensemble `ticket_files` reçoit les pièces jointes des
demandes : documents, images, archives et fichiers texte.
"""

import os

from flask import current_app
from flask_uploads import DOCUMENTS, IMAGES, UploadSet, configure_uploads

# Extensions autorisées : documents du cours + images + archives/texte
TICKET_EXTENSIONS = DOCUMENTS + IMAGES + ("zip", "txt", "csv")

# Nom alphanumérique obligatoire pour Flask-Reuploaded ; la configuration
# associée est UPLOADED_TICKETFILES_DEST (cf. TD3 §1).
ticket_files = UploadSet("ticketfiles", TICKET_EXTENSIONS)


def init_uploads(app):
    """Configure le dossier de destination et enregistre l'UploadSet.

    Le dossier vient de UPLOAD_FOLDER (Config) pour rester aligné avec
    MAX_CONTENT_LENGTH et la suppression des demandes.
    """
    destination = app.config["UPLOAD_FOLDER"]
    os.makedirs(destination, exist_ok=True)
    app.config["UPLOADED_TICKETFILES_DEST"] = destination
    configure_uploads(app, ticket_files)


def remove_uploaded_file(file_path):
    """Supprime un fichier du dossier uploads sans sortir de ce dossier."""
    upload_folder = os.path.realpath(current_app.config["UPLOAD_FOLDER"])
    path = os.path.realpath(os.path.join(upload_folder, file_path))
    if not path.startswith(upload_folder + os.sep):
        return
    try:
        if os.path.isfile(path):
            os.remove(path)
    except OSError:
        # Un fichier absent ou verrouillé ne bloque pas la suppression
        pass


def remove_ticket_files(ticket):
    """Supprime les fichiers des pièces jointes d'une demande."""
    for attachment in ticket.attachments:
        remove_uploaded_file(attachment.file_path)
