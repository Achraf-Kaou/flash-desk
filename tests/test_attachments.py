"""Tests unittest des pièces jointes (Flask-Reuploaded, cf. TD3-2026).

Lancer : python -m unittest discover -s tests -v
"""

import io
import os
import shutil
import tempfile
import unittest

from app import create_app
from app.extensions import db
from app.models import (
    ROLE_ADMIN,
    ROLE_AGENT,
    ROLE_USER,
    Attachment,
    Ticket,
    User,
)
from app.permissions import (
    can_delete_attachment,
    can_upload_attachment,
)
from app.uploads import init_uploads
from config import TestConfig


class AttachmentsTestCase(unittest.TestCase):
    """Upload, téléchargement et suppression des pièces jointes."""

    def setUp(self):
        self.app = create_app(TestConfig)
        # Dossier d'uploads isolé pour chaque test
        self.uploads_dir = tempfile.mkdtemp()
        self.app.config["UPLOAD_FOLDER"] = self.uploads_dir
        init_uploads(self.app)

        self.ctx = self.app.app_context()
        self.ctx.push()
        db.create_all()
        self.client = self.app.test_client()

        self.admin = self._create_user("admin1", ROLE_ADMIN)
        self.agent = self._create_user("agent1", ROLE_AGENT)
        self.karim = self._create_user("karim", ROLE_USER)
        self.salma = self._create_user("salma", ROLE_USER)

        self.t_karim = self._create_ticket("Demande de Karim", self.karim)
        self.t_karim2 = self._create_ticket("Autre demande", self.karim)
        self.t_salma = self._create_ticket("Demande de Salma", self.salma)

    def _create_user(self, username, role):
        user = User(
            username=username,
            email=f"{username}@example.com",
            role=role,
        )
        user.set_password("motdepasse1")
        db.session.add(user)
        db.session.commit()
        return user

    def _create_ticket(self, title, creator):
        ticket = Ticket(
            title=title,
            description=f"Description de {title}.",
            created_by_id=creator.id,
        )
        db.session.add(ticket)
        db.session.commit()
        return ticket

    def _login(self, username):
        return self.client.post(
            "/auth/login",
            data={"username": username, "password": "motdepasse1"},
        )

    def _upload(
        self,
        ticket_id,
        filename,
        content=b"%PDF-1.4 contenu de test",
        content_type="application/pdf",
    ):
        return self.client.post(
            f"/tickets/{ticket_id}/attachments",
            data={
                "file": (io.BytesIO(content), filename, content_type),
                "submit": "Téléverser",
            },
            content_type="multipart/form-data",
        )

    def _add_attachment(self, ticket, uploader, filename="rapport.pdf"):
        """Dépose une pièce jointe via la route (utilisateur connecté)."""
        self._login(uploader.username)
        resp = self._upload(ticket.id, filename)
        self.assertEqual(resp.status_code, 302)
        self.client.get("/auth/logout")
        return Attachment.query.filter_by(ticket_id=ticket.id).first()

    def tearDown(self):
        db.session.remove()
        db.drop_all()
        self.ctx.pop()
        shutil.rmtree(self.uploads_dir, ignore_errors=True)

    # --- Upload ---

    def test_upload_exige_connexion(self):
        """Un visiteur anonyme ne dépose pas de pièce jointe."""
        resp = self._upload(self.t_karim.id, "rapport.pdf")
        self.assertEqual(resp.status_code, 302)
        self.assertIn("/auth/login", resp.headers["Location"])
        self.assertEqual(Attachment.query.count(), 0)

    def test_upload_pdf_par_auteur(self):
        """L'auteur dépose un PDF : ligne Attachment, fichier et log."""
        contenu = b"%PDF-1.4 contenu de test"
        self._login("karim")
        resp = self._upload(
            self.t_karim.id, "rapport.pdf", content=contenu
        )
        self.assertEqual(resp.status_code, 302)
        self.assertIn(
            f"/tickets/{self.t_karim.id}", resp.headers["Location"]
        )

        self.assertEqual(Attachment.query.count(), 1)
        attachment = Attachment.query.first()
        self.assertEqual(attachment.filename, "rapport.pdf")
        self.assertEqual(attachment.ticket_id, self.t_karim.id)
        self.assertEqual(attachment.uploaded_by_id, self.karim.id)
        self.assertEqual(attachment.file_size, len(contenu))
        chemin = os.path.join(self.uploads_dir, attachment.file_path)
        self.assertTrue(os.path.isfile(chemin))
        with open(chemin, "rb") as fichier:
            self.assertEqual(fichier.read(), contenu)

    def test_upload_image_par_agent(self):
        """Un agent dépose une image sur la demande d'un utilisateur."""
        self._login("agent1")
        resp = self._upload(
            self.t_salma.id, "photo.png", b"\x89PNG", "image/png"
        )
        self.assertEqual(resp.status_code, 302)
        self.assertEqual(Attachment.query.count(), 1)

    def test_upload_extension_refusee(self):
        """Une extension interdite (exe) est refusée par UploadNotAllowed."""
        self._login("karim")
        resp = self._upload(
            self.t_karim.id,
            "virus.exe",
            b"MZ",
            "application/octet-stream",
        )
        self.assertEqual(resp.status_code, 302)
        self.assertEqual(Attachment.query.count(), 0)
        self.assertEqual(os.listdir(self.uploads_dir), [])

        resp = self.client.get(
            f"/tickets/{self.t_karim.id}", follow_redirects=True
        )
        self.assertIn("Type de fichier non autorisé".encode(), resp.data)

    def test_upload_nom_dangereux_reste_dans_uploads(self):
        """Un nom avec traversée de dossier est nettoyé (secure_filename)."""
        self._login("karim")
        resp = self._upload(self.t_karim.id, "../../evil.txt", b"texte")
        self.assertEqual(resp.status_code, 302)
        attachment = Attachment.query.first()
        self.assertIsNotNone(attachment)
        self.assertEqual(attachment.filename, "evil.txt")
        self.assertNotIn("..", attachment.stored_filename)
        self.assertEqual(os.listdir(self.uploads_dir), [attachment.file_path])
        self.assertFalse(
            os.path.exists(
                os.path.join(os.path.dirname(self.uploads_dir), "evil.txt")
            )
        )

    def test_upload_sans_fichier_refuse(self):
        """Le formulaire FileRequired refuse un envoi vide."""
        self._login("karim")
        resp = self.client.post(
            f"/tickets/{self.t_karim.id}/attachments",
            data={},
            follow_redirects=True,
        )
        self.assertEqual(resp.status_code, 200)
        self.assertIn("Choisissez un fichier".encode(), resp.data)
        self.assertEqual(Attachment.query.count(), 0)

    def test_upload_refuse_sur_demande_d_un_autre(self):
        """Un utilisateur ne joint pas de fichier à la demande d'un autre."""
        self._login("salma")
        resp = self._upload(self.t_karim.id, "rapport.pdf")
        self.assertEqual(resp.status_code, 403)
        self.assertEqual(Attachment.query.count(), 0)

    # --- Téléchargement ---

    def test_telechargement_par_auteur_agent_admin(self):
        """Auteur, agent et admin téléchargent le fichier avec son nom."""
        contenu = b"%PDF-1.4 contenu de test"
        attachment = self._add_attachment(
            self.t_karim, self.karim, "rapport.pdf"
        )
        url = (
            f"/tickets/{self.t_karim.id}/attachments/{attachment.id}"
            "/download"
        )
        for username in ("karim", "agent1", "admin1"):
            self._login(username)
            resp = self.client.get(url)
            self.assertEqual(resp.status_code, 200)
            self.assertEqual(resp.data, contenu)
            self.assertIn(
                "attachment", resp.headers["Content-Disposition"]
            )
            self.assertIn("rapport.pdf", resp.headers["Content-Disposition"])
            resp.close()
            self.client.get("/auth/logout")

    def test_telechargement_refuse_autre_utilisateur(self):
        """Un autre utilisateur reçoit 403 sur le téléchargement."""
        attachment = self._add_attachment(self.t_karim, self.karim)
        self._login("salma")
        resp = self.client.get(
            f"/tickets/{self.t_karim.id}/attachments/{attachment.id}"
            "/download"
        )
        self.assertEqual(resp.status_code, 403)

    def test_telechargement_anonyme_redirige(self):
        """Sans session, le téléchargement renvoie vers la connexion."""
        attachment = self._add_attachment(self.t_karim, self.karim)
        resp = self.client.get(
            f"/tickets/{self.t_karim.id}/attachments/{attachment.id}"
            "/download"
        )
        self.assertEqual(resp.status_code, 302)
        self.assertIn("/auth/login", resp.headers["Location"])

    def test_telechargement_mauvais_ticket_ou_fichier_absent(self):
        """Pièce jointe d'un autre ticket ou fichier absent : 404."""
        attachment = self._add_attachment(self.t_karim, self.karim)
        self._login("karim")
        resp = self.client.get(
            f"/tickets/{self.t_karim2.id}/attachments/{attachment.id}"
            "/download"
        )
        self.assertEqual(resp.status_code, 404)

        os.remove(os.path.join(self.uploads_dir, attachment.file_path))
        resp = self.client.get(
            f"/tickets/{self.t_karim.id}/attachments/{attachment.id}"
            "/download"
        )
        self.assertEqual(resp.status_code, 404)

    # --- Suppression d'une pièce jointe ---

    def test_suppression_par_auteur_du_depot(self):
        """L'auteur du dépôt supprime la pièce jointe et le fichier."""
        attachment = self._add_attachment(
            self.t_karim, self.karim, "rapport.pdf"
        )
        chemin = os.path.join(self.uploads_dir, attachment.file_path)
        attachment_id = attachment.id

        self._login("karim")
        resp = self.client.post(
            f"/tickets/{self.t_karim.id}/attachments/"
            f"{attachment_id}/delete"
        )
        self.assertEqual(resp.status_code, 302)
        self.assertIsNone(db.session.get(Attachment, attachment_id))
        self.assertFalse(os.path.exists(chemin))

    def test_suppression_refusee_agent_et_autre_utilisateur(self):
        """Seuls l'admin et l'auteur du dépôt suppriment une pièce jointe."""
        attachment = self._add_attachment(self.t_karim, self.karim)
        attachment_id = attachment.id
        url = (
            f"/tickets/{self.t_karim.id}/attachments/{attachment_id}/delete"
        )
        for username in ("agent1", "salma"):
            self._login(username)
            resp = self.client.post(url)
            self.assertEqual(resp.status_code, 403)
            self.client.get("/auth/logout")
        self.assertIsNotNone(db.session.get(Attachment, attachment_id))

    def test_suppression_par_admin(self):
        """L'admin supprime la pièce jointe déposée par un autre."""
        attachment = self._add_attachment(self.t_salma, self.salma)
        chemin = os.path.join(self.uploads_dir, attachment.file_path)
        self._login("admin1")
        resp = self.client.post(
            f"/tickets/{self.t_salma.id}/attachments/"
            f"{attachment.id}/delete"
        )
        self.assertEqual(resp.status_code, 302)
        self.assertEqual(Attachment.query.count(), 0)
        self.assertFalse(os.path.exists(chemin))

    def test_suppression_mauvais_ticket_renvoie_404(self):
        """Supprimer une pièce jointe via un autre ticket donne 404."""
        attachment = self._add_attachment(self.t_karim, self.karim)
        self._login("karim")
        resp = self.client.post(
            f"/tickets/{self.t_karim2.id}/attachments/"
            f"{attachment.id}/delete"
        )
        self.assertEqual(resp.status_code, 404)

    # --- Taille maximale et suppression de la demande ---

    def test_fichier_trop_volumineux_renvoie_413(self):
        """MAX_CONTENT_LENGTH dépassé : page 413, aucun fichier enregistré."""
        # Connexion d'abord : la limite de 16 octets bloquerait le formulaire
        self._login("karim")
        self.app.config["MAX_CONTENT_LENGTH"] = 16
        resp = self._upload(
            self.t_karim.id, "gros.pdf", b"x" * 200
        )
        self.assertEqual(resp.status_code, 413)
        self.assertIn("trop volumineux".encode(), resp.data)
        self.assertEqual(Attachment.query.count(), 0)
        self.assertEqual(os.listdir(self.uploads_dir), [])

    def test_suppression_demande_retire_les_pieces_jointes(self):
        """Supprimer la demande efface ses pièces jointes et fichiers."""
        attachment = self._add_attachment(self.t_karim, self.karim)
        chemin = os.path.join(self.uploads_dir, attachment.file_path)
        self._login("admin1")
        resp = self.client.post(f"/tickets/{self.t_karim.id}/delete")
        self.assertEqual(resp.status_code, 302)
        self.assertEqual(Attachment.query.count(), 0)
        self.assertFalse(os.path.exists(chemin))

    # --- Affichage dans le détail ---

    def test_detail_affiche_pieces_jointes_et_formulaire(self):
        """Le détail liste les pièces jointes et le formulaire d'ajout."""
        self._login("karim")
        resp = self.client.get(f"/tickets/{self.t_karim.id}")
        self.assertEqual(resp.status_code, 200)
        self.assertIn("Pièces jointes".encode(), resp.data)
        self.assertIn("Téléverser".encode(), resp.data)
        self.assertIn(b"multipart/form-data", resp.data)

        attachment = self._add_attachment(
            self.t_karim, self.karim, "contrat.pdf"
        )
        self._login("agent1")
        resp = self.client.get(f"/tickets/{self.t_karim.id}")
        self.assertIn(b"contrat.pdf", resp.data)
        self.assertIn(
            f"/tickets/{self.t_karim.id}/attachments/{attachment.id}/download"
            .encode(),
            resp.data,
        )

    # --- Permissions (fonctions pures) ---

    def test_permissions_pieces_jointes(self):
        """L'ajout suit la consultation ; la suppression est au déposant/admin."""
        self.assertTrue(
            can_upload_attachment(self.karim, self.t_karim)
        )
        self.assertFalse(
            can_upload_attachment(self.salma, self.t_karim)
        )
        self.assertTrue(can_upload_attachment(self.agent, self.t_karim))
        self.assertTrue(can_upload_attachment(self.admin, self.t_karim))
        self.assertFalse(can_upload_attachment(None, self.t_karim))

        attachment = self._add_attachment(self.t_karim, self.karim)
        self.assertTrue(can_delete_attachment(self.karim, attachment))
        self.assertTrue(can_delete_attachment(self.admin, attachment))
        self.assertFalse(can_delete_attachment(self.salma, attachment))
        self.assertFalse(can_delete_attachment(self.agent, attachment))
        self.assertFalse(can_delete_attachment(None, attachment))
        self.assertFalse(can_delete_attachment(self.admin, None))


if __name__ == "__main__":
    unittest.main()
