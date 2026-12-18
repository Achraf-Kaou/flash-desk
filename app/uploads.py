"""Configuration des uploads Flask-Reuploaded (cf. TD3-2026, w3.txt).

Flask-Reuploaded remplace Flask-Uploads avec la même API (cf. README,
écarts connus). L'ensemble `ticket_files` reçoit les pièces jointes des
demandes : documents, images, archives et fichiers texte.
"""

import os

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
