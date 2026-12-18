"""Tests unittest complémentaires de FlaskDesk (phase 11).

Couvre les cas limites peu testés ailleurs : modèles et permissions,
inscription/connexion/réinitialisation, sécurité des demandes (champs
forgés, échappement HTML), uploads (zip, traversée de chemin), API (jeton
expiré, compte désactivé, pagination bornée, 404 JSON).

Sources : Mega-Tutorial ch.3, ch.5, ch.8, ch.15.4 (unittest) ;
w3_Sécurité avec Flask ; w3_Sécuriser les API-REST ; TD3-2026.
Lancer : python -m unittest discover -s tests -v
"""

import io
import os
import shutil
import tempfile
import unittest
from datetime import timedelta
from unittest.mock import patch

from flask_jwt_extended import create_access_token

from app import create_app
from app.api.tokens import black_list
from app.auth.decorators import roles_required
from app.extensions import db
from app.models import (
    ROLE_ADMIN,
    ROLE_AGENT,
    ROLE_USER,
    STATUS_PENDING,
    STATUS_RESOLVED,
    ActivityLog,
    Attachment,
    Comment,
    Ticket,
    User,
)
from app.permissions import can_delete_attachment, can_upload_attachment
from app.uploads import init_uploads, remove_uploaded_file
from config import TestConfig


class ComplementsTestCase(unittest.TestCase):
    """Cas limites web, modèles, permissions, uploads et API."""

    def setUp(self):
        black_list.clear()
        self.app = create_app(TestConfig)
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
        self.t_salma = self._create_ticket("Demande de Salma", self.salma)

    def _create_user(self, username, role, active=True):
        user = User(
            username=username,
            email=f"{username}@example.com",
            role=role,
            is_active=active,
        )
        user.set_password("motdepasse1")
        db.session.add(user)
        db.session.commit()
        return user

    def _create_ticket(self, title, creator):
        ticket = Ticket(
            title=title,
            description=f"Description de {title}.",
            status=STATUS_PENDING,
            priority="Moyenne",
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

    def _api_headers(self, user):
        resp = self.client.post(
            "/api/token",
            json={"email": user.email, "password": "motdepasse1"},
        )
        self.assertEqual(resp.status_code, 200)
        token = resp.get_json()["access_token"]
        return {"Authorization": f"Bearer {token}"}

    def tearDown(self):
        db.session.remove()
        db.drop_all()
        self.ctx.pop()
        shutil.rmtree(self.uploads_dir, ignore_errors=True)
        black_list.clear()

    # --- Modèles et permissions ---

    def test_roles_required_sans_role_leve_une_erreur(self):
        """roles_required() sans rôle est une erreur de programmation."""
        with self.assertRaises(ValueError):
            roles_required()

    def test_permissions_pieces_jointes(self):
        """Ajout = consultation ; suppression = admin ou déposant."""
        self.assertTrue(can_upload_attachment(self.karim, self.t_karim))
        self.assertFalse(can_upload_attachment(self.salma, self.t_karim))
        self.assertTrue(can_upload_attachment(self.agent, self.t_karim))
        self.assertTrue(can_upload_attachment(self.admin, self.t_karim))
        self.assertFalse(can_upload_attachment(None, self.t_karim))

        piece_karim = Attachment(
            filename="rapport.pdf",
            stored_filename="rapport-unique.pdf",
            file_path="rapport-unique.pdf",
            uploaded_by_id=self.karim.id,
        )
        self.assertTrue(
            can_delete_attachment(self.karim, piece_karim)
        )
        self.assertTrue(can_delete_attachment(self.admin, piece_karim))
        self.assertFalse(can_delete_attachment(self.agent, piece_karim))
        self.assertFalse(can_delete_attachment(self.salma, piece_karim))
        self.assertFalse(can_delete_attachment(None, piece_karim))
        self.assertFalse(can_delete_attachment(self.admin, None))

    def test_modeles_str_repr_et_has_role(self):
        """Représentations lisibles et contrôle de rôle des modèles."""
        self.assertEqual(str(self.karim), "karim")
        self.assertIn("karim", repr(self.karim))
        self.assertTrue(self.karim.has_role(ROLE_USER))
        self.assertFalse(self.karim.has_role(ROLE_ADMIN))
        self.assertEqual(str(self.t_karim), "Demande de Karim")
        self.assertIn("Ticket", repr(self.t_karim))
        log = ActivityLog(action="test_action", user_id=self.karim.id)
        self.assertEqual(str(log), "test_action")

    def test_suppression_ticket_en_cascade(self):
        """Supprimer une demande efface pièces jointes, commentaires et logs."""
        db.session.add_all(
            [
                Comment(
                    content="Un commentaire",
                    ticket_id=self.t_karim.id,
                    user_id=self.karim.id,
                ),
                Attachment(
                    filename="a.txt",
                    stored_filename="a-unique.txt",
                    file_path="a-unique.txt",
                    ticket_id=self.t_karim.id,
                    uploaded_by_id=self.karim.id,
                ),
                ActivityLog(
                    action="test_action",
                    ticket_id=self.t_karim.id,
                    user_id=self.karim.id,
                ),
            ]
        )
        db.session.commit()

        db.session.delete(self.t_karim)
        db.session.commit()

        self.assertEqual(
            Comment.query.filter_by(ticket_id=self.t_karim.id).count(), 0
        )
        self.assertEqual(
            Attachment.query.filter_by(ticket_id=self.t_karim.id).count(), 0
        )
        self.assertEqual(
            ActivityLog.query.filter_by(ticket_id=self.t_karim.id).count(), 0
        )

    # --- Authentification : cas limites ---

    def test_inscription_normalise_email_en_minuscules(self):
        """L'adresse e-mail est nettoyée et passée en minuscules."""
        resp = self.client.post(
            "/auth/register",
            data={
                "username": "salma2",
                "email": "Salma2@Example.COM",
                "password": "motdepasse2",
                "password2": "motdepasse2",
            },
        )
        self.assertEqual(resp.status_code, 302)
        user = User.query.filter_by(username="salma2").first()
        self.assertIsNotNone(user)
        self.assertEqual(user.email, "salma2@example.com")
        self.assertEqual(user.role, ROLE_USER)

    def test_inscription_refuse_email_deja_utilise(self):
        """Un e-mail déjà enregistré est refusé par validate_email."""
        resp = self.client.post(
            "/auth/register",
            data={
                "username": "nouveau",
                "email": "karim@example.com",
                "password": "motdepasse2",
                "password2": "motdepasse2",
            },
        )
        self.assertEqual(resp.status_code, 200)
        self.assertIn("déjà utilisée".encode(), resp.data)
        self.assertIsNone(User.query.filter_by(username="nouveau").first())

    def test_inscription_refuse_mot_de_passe_court_ou_different(self):
        """Mot de passe trop court ou confirmation différente : refusé."""
        cas = [
            {"password": "court", "password2": "court"},
            {"password": "motdepasse2", "password2": "motdepasse3"},
        ]
        for mdp in cas:
            resp = self.client.post(
                "/auth/register",
                data={
                    "username": "nouveau",
                    "email": "nouveau@example.com",
                    **mdp,
                },
            )
            self.assertEqual(resp.status_code, 200)
        self.assertIsNone(User.query.filter_by(username="nouveau").first())

    def test_pages_auth_redirigent_utilisateur_connecte(self):
        """Un utilisateur connecté est renvoyé à l'accueil sur les pages auth."""
        self._login("karim")
        token = self.karim.get_reset_password_token()
        for url in (
            "/auth/register",
            "/auth/login",
            "/auth/reset_password_request",
            f"/auth/reset_password/{token}",
        ):
            resp = self.client.get(url)
            self.assertEqual(resp.status_code, 302, url)
            self.assertEqual(resp.headers["Location"], "/", url)

    def test_login_refuse_compte_desactive(self):
        """Un compte désactivé ne peut pas se connecter."""
        self._create_user("inactif", ROLE_USER, active=False)
        resp = self.client.post(
            "/auth/login",
            data={"username": "inactif", "password": "motdepasse1"},
            follow_redirects=True,
        )
        self.assertEqual(resp.status_code, 200)
        self.assertIn("désactivé".encode(), resp.data)
        resp = self.client.get("/tickets/")
        self.assertEqual(resp.status_code, 302)
        self.assertIn("/auth/login", resp.headers["Location"])

    def test_login_next_relatif_est_honore(self):
        """Un argument next relatif renvoie vers la page demandée (ch.5.7)."""
        resp = self.client.post(
            "/auth/login?next=/tickets/",
            data={"username": "karim", "password": "motdepasse1"},
        )
        self.assertEqual(resp.status_code, 302)
        self.assertEqual(resp.headers["Location"], "/tickets/")

    def test_logout_anonyme_redirige_vers_login(self):
        """La déconnexion exige une session (Flask-Login ch.5.6)."""
        resp = self.client.get("/auth/logout")
        self.assertEqual(resp.status_code, 302)
        self.assertIn("/auth/login", resp.headers["Location"])

    def test_reset_password_mot_de_passe_invalide_refuse(self):
        """Un nouveau mot de passe invalide ne modifie pas le compte."""
        token = self.karim.get_reset_password_token()
        resp = self.client.post(
            f"/auth/reset_password/{token}",
            data={"password": "court", "password2": "court"},
        )
        self.assertEqual(resp.status_code, 200)
        db.session.refresh(self.karim)
        self.assertTrue(self.karim.check_password("motdepasse1"))

    @patch("app.auth.routes.send_password_reset_email")
    def test_demande_reset_email_normalise_en_minuscules(self, mock_envoi):
        """Une adresse saisie en majuscules retrouve le compte."""
        resp = self.client.post(
            "/auth/reset_password_request",
            data={"email": "KARIM@EXAMPLE.COM"},
        )
        self.assertEqual(resp.status_code, 302)
        mock_envoi.assert_called_once()
        self.assertEqual(mock_envoi.call_args[0][0].id, self.karim.id)

    # --- Sécurité des demandes web ---

    def test_creation_ticket_ignore_champs_forges(self):
        """Le statut et l'auteur ne peuvent pas être forcés par le formulaire."""
        self._login("karim")
        resp = self.client.post(
            "/tickets/new",
            data={
                "title": "Demande forgée",
                "description": "Tentative de forcer le statut.",
                "priority": "Haute",
                "status": STATUS_RESOLVED,
                "created_by_id": self.salma.id,
                "assigned_to_id": self.agent.id,
            },
        )
        self.assertEqual(resp.status_code, 302)
        ticket = Ticket.query.filter_by(title="Demande forgée").first()
        self.assertIsNotNone(ticket)
        self.assertEqual(ticket.status, STATUS_PENDING)
        self.assertEqual(ticket.created_by_id, self.karim.id)
        self.assertIsNone(ticket.assigned_to_id)

    def test_titre_echappe_le_html(self):
        """Le titre saisi est échappé dans le détail (pas de XSS)."""
        self._login("karim")
        resp = self.client.post(
            "/tickets/new",
            data={
                "title": "<script>alert(1)</script>",
                "description": "Description avec balise.",
                "priority": "Basse",
            },
        )
        self.assertEqual(resp.status_code, 302)
        ticket = Ticket.query.filter_by(
            title="<script>alert(1)</script>"
        ).first()
        self.assertIsNotNone(ticket)
        resp = self.client.get(f"/tickets/{ticket.id}")
        self.assertEqual(resp.status_code, 200)
        self.assertNotIn(b"<script>alert(1)</script>", resp.data)
        self.assertIn(b"&lt;script&gt;alert(1)&lt;/script&gt;", resp.data)

    def test_modification_ticket_formulaire_invalide(self):
        """Une modification invalide réaffiche le formulaire sans changer la base."""
        self._login("karim")
        resp = self.client.post(
            f"/tickets/{self.t_karim.id}/edit",
            data={
                "title": "ab",
                "description": "",
                "priority": "Haute",
            },
        )
        self.assertEqual(resp.status_code, 200)
        db.session.refresh(self.t_karim)
        self.assertEqual(self.t_karim.title, "Demande de Karim")
        self.assertEqual(self.t_karim.priority, "Moyenne")

    # --- Uploads ---

    def test_upload_archive_zip_acceptee(self):
        """Un fichier zip est accepté par l'UploadSet (TD3)."""
        self._login("karim")
        resp = self.client.post(
            f"/tickets/{self.t_karim.id}/attachments",
            data={
                "file": (
                    io.BytesIO(b"PK\x03\x04 archive de test"),
                    "archive.zip",
                    "application/zip",
                ),
                "submit": "Téléverser",
            },
            content_type="multipart/form-data",
        )
        self.assertEqual(resp.status_code, 302)
        piece = Attachment.query.filter_by(
            ticket_id=self.t_karim.id, filename="archive.zip"
        ).first()
        self.assertIsNotNone(piece)
        self.assertTrue(
            os.path.isfile(os.path.join(self.uploads_dir, piece.file_path))
        )

    def test_remove_uploaded_file_refuse_traversee_et_absent(self):
        """La suppression ne sort pas du dossier uploads et tolère l'absence."""
        outside = os.path.join(
            os.path.dirname(self.uploads_dir), "outside-test.txt"
        )
        with open(outside, "w", encoding="utf-8") as fichier:
            fichier.write("hors uploads")
        try:
            remove_uploaded_file(f"../{os.path.basename(outside)}")
            self.assertTrue(os.path.isfile(outside))
        finally:
            if os.path.isfile(outside):
                os.remove(outside)

        # Fichier absent : aucune exception
        remove_uploaded_file("fichier-absent.txt")

        # Fichier légitime dans uploads : supprimé
        inside = os.path.join(self.uploads_dir, "interieur.txt")
        with open(inside, "w", encoding="utf-8") as fichier:
            fichier.write("dans uploads")
        remove_uploaded_file("interieur.txt")
        self.assertFalse(os.path.exists(inside))

    # --- API : cas limites ---

    def test_api_route_inconnue_renvoie_json_404(self):
        """Une URL /api inconnue renvoie une 404 JSON, pas une page HTML."""
        resp = self.client.get("/api/inconnue")
        self.assertEqual(resp.status_code, 404)
        self.assertEqual(resp.content_type, "application/json")
        self.assertIn("message", resp.get_json())

    def test_api_jeton_expire_renvoie_401_json(self):
        """Un jeton expiré est refusé avec un message JSON."""
        token = create_access_token(
            identity=str(self.karim.id),
            expires_delta=timedelta(seconds=-1),
        )
        resp = self.client.get(
            "/api/me", headers={"Authorization": f"Bearer {token}"}
        )
        self.assertEqual(resp.status_code, 401)
        self.assertIn("expiré", resp.get_json()["message"])

    def test_api_compte_desactive_apres_jeton_renvoie_401(self):
        """Un compte désactivé perd l'accès même avec un jeton valide."""
        headers = self._api_headers(self.karim)
        self.karim.is_active = False
        db.session.commit()
        resp = self.client.get("/api/me", headers=headers)
        self.assertEqual(resp.status_code, 401)
        self.assertIn("désactivé", resp.get_json()["message"])

    def test_api_inscription_corps_non_objet_refuse(self):
        """Un corps JSON qui n'est pas un objet renvoie 400."""
        resp = self.client.post("/api/users", json=["pas", "un", "objet"])
        self.assertEqual(resp.status_code, 400)
        self.assertIn("message", resp.get_json())

    def test_api_per_page_borne_entre_1_et_100(self):
        """per_page est limité entre 1 et 100 (GET /api/tickets)."""
        headers = self._api_headers(self.admin)
        resp = self.client.get("/api/tickets?per_page=0", headers=headers)
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.get_json()["meta"]["per_page"], 1)

        resp = self.client.get("/api/tickets?per_page=500", headers=headers)
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.get_json()["meta"]["per_page"], 100)


if __name__ == "__main__":
    unittest.main()
