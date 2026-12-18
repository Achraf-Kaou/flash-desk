"""Tests unittest de l'authentification (cf. Mega-Tutorial ch.15.4).

Lancer : python -m unittest discover -s tests -v
"""

import unittest
from time import sleep, time
from unittest.mock import patch

from app import create_app
from app.email import send_password_reset_email
from app.extensions import db, mail
from app.models import User
from config import TestConfig


class AuthTestCase(unittest.TestCase):
    """Inscription, connexion, déconnexion et réinitialisation."""

    def setUp(self):
        self.app = create_app(TestConfig)
        self.ctx = self.app.app_context()
        self.ctx.push()
        db.create_all()
        self.client = self.app.test_client()

        self.user = User(
            username="karim", email="karim@example.com", role="user"
        )
        self.user.set_password("motdepasse1")
        db.session.add(self.user)
        db.session.commit()

    def tearDown(self):
        db.session.remove()
        db.drop_all()
        self.ctx.pop()

    def test_hachage_du_mot_de_passe(self):
        """Le mot de passe est haché et vérifiable (w3_Sécurité avec Flask)."""
        self.assertNotEqual(self.user.password_hash, "motdepasse1")
        self.assertTrue(self.user.check_password("motdepasse1"))
        self.assertFalse(self.user.check_password("mauvais"))

    def test_inscription_cree_un_utilisateur(self):
        """POST /auth/register crée un compte avec le rôle user."""
        resp = self.client.post(
            "/auth/register",
            data={
                "username": "salma",
                "email": "salma@example.com",
                "password": "motdepasse2",
                "password2": "motdepasse2",
            },
            follow_redirects=True,
        )
        self.assertEqual(resp.status_code, 200)
        salma = User.query.filter_by(username="salma").first()
        self.assertIsNotNone(salma)
        self.assertEqual(salma.role, "user")
        self.assertTrue(salma.check_password("motdepasse2"))

    def test_inscription_refuse_un_doublon(self):
        """Un nom d'utilisateur déjà pris est refusé par validate_username."""
        resp = self.client.post(
            "/auth/register",
            data={
                "username": "karim",
                "email": "autre@example.com",
                "password": "motdepasse2",
                "password2": "motdepasse2",
            },
        )
        self.assertEqual(resp.status_code, 200)
        self.assertIn(b"d\xc3\xa9j\xc3\xa0 utilis\xc3\xa9", resp.data)
        self.assertEqual(User.query.filter_by(username="karim").count(), 1)

    def test_connexion_et_deconnexion(self):
        """Login ouvre la session, logout la ferme (Flask-Login ch.5.5-5.6)."""
        resp = self.client.post(
            "/auth/login",
            data={"username": "karim", "password": "motdepasse1"},
            follow_redirects=True,
        )
        self.assertEqual(resp.status_code, 200)
        self.assertIn("Bonjour, karim".encode(), resp.data)

        resp = self.client.get("/auth/logout", follow_redirects=True)
        self.assertEqual(resp.status_code, 200)
        self.assertIn(b"Vous \xc3\xaates d\xc3\xa9connect\xc3\xa9", resp.data)

    def test_login_refuse_un_mauvais_mot_de_passe(self):
        """Un mot de passe incorrect renvoie vers la connexion."""
        resp = self.client.post(
            "/auth/login",
            data={"username": "karim", "password": "mauvais"},
        )
        self.assertEqual(resp.status_code, 302)
        self.assertIn("/auth/login", resp.headers["Location"])

    def test_login_ignore_next_externe(self):
        """Un next absolu vers un autre site est ignoré (ch.5.7)."""
        resp = self.client.post(
            "/auth/login?next=http://site-malveillant.example/",
            data={"username": "karim", "password": "motdepasse1"},
        )
        self.assertEqual(resp.status_code, 302)
        self.assertNotIn("site-malveillant", resp.headers["Location"])
        self.assertEqual(resp.headers["Location"], "/")

    def test_jeton_reset_valide_invalide_expire(self):
        """Le jeton JWT signe l'identifiant et expire (w4 §3.2)."""
        token = self.user.get_reset_password_token()
        self.assertEqual(
            User.verify_reset_password_token(token).id, self.user.id
        )
        self.assertIsNone(User.verify_reset_password_token("jeton.invalide"))
        expire = self.user.get_reset_password_token(expires_in=-10)
        self.assertIsNone(User.verify_reset_password_token(expire))

    def test_reinitialisation_du_mot_de_passe(self):
        """Le lien valide affiche le formulaire et change le mot de passe."""
        token = self.user.get_reset_password_token()
        resp = self.client.get(f"/auth/reset_password/{token}")
        self.assertEqual(resp.status_code, 200)

        resp = self.client.post(
            f"/auth/reset_password/{token}",
            data={"password": "nouveaupass", "password2": "nouveaupass"},
        )
        self.assertEqual(resp.status_code, 302)
        db.session.refresh(self.user)
        self.assertTrue(self.user.check_password("nouveaupass"))
        self.assertFalse(self.user.check_password("motdepasse1"))

    def test_jeton_invalide_redirige(self):
        """Un jeton invalide renvoie vers la demande de réinitialisation."""
        resp = self.client.get("/auth/reset_password/inexistant")
        self.assertEqual(resp.status_code, 302)
        self.assertIn("/auth/reset_password_request", resp.headers["Location"])

    @patch("app.auth.routes.send_password_reset_email")
    def test_demande_reset_email_inconnu(self, mock_envoi):
        """Aucun e-mail n'est envoyé pour une adresse inconnue (w4 §3.1)."""
        resp = self.client.post(
            "/auth/reset_password_request",
            data={"email": "inconnu@example.com"},
        )
        self.assertEqual(resp.status_code, 302)
        mock_envoi.assert_not_called()

    @patch("app.auth.routes.send_password_reset_email")
    def test_demande_reset_email_connu(self, mock_envoi):
        """Un e-mail est déclenché pour une adresse enregistrée."""
        resp = self.client.post(
            "/auth/reset_password_request",
            data={"email": "karim@example.com"},
        )
        self.assertEqual(resp.status_code, 302)
        mock_envoi.assert_called_once()

    def test_email_reset_envoye_en_asynchrone(self):
        """L'e-mail part dans un thread et contient le lien complet."""
        with self.app.test_request_context(base_url="http://localhost"):
            with mail.record_messages() as outbox:
                send_password_reset_email(self.user)
                limite = time() + 3
                while not outbox and time() < limite:
                    sleep(0.05)
                self.assertEqual(len(outbox), 1)
                message = outbox[0]
                self.assertEqual(message.recipients, ["karim@example.com"])
                self.assertIn("/auth/reset_password/", message.html)
                self.assertIn("http://localhost/auth/reset_password/", message.body)


if __name__ == "__main__":
    unittest.main()
