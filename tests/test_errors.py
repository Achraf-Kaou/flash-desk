"""Tests unittest des pages d'erreur et des journaux (phase 10).

Sources : Mega-Tutorial ch.7.3 (pages 404/500, rollback de session),
ch.7.5 (RotatingFileHandler, Listing 7.7), ch.15.1 (blueprint d'erreurs),
ch.8 et ch.15.4 (unittest).
Lancer : python -m unittest discover -s tests -v
"""

import logging
import os
import tempfile
import unittest
from logging.handlers import RotatingFileHandler

from app import create_app
from app.extensions import db
from app.models import ROLE_USER, Ticket, User
from config import TestConfig


class ErrorsAndLogsTestCase(unittest.TestCase):
    """Pages 403/404/500 et journal fichier rotatif."""

    def setUp(self):
        self.tmpdir = tempfile.TemporaryDirectory()
        self.log_file = os.path.join(self.tmpdir.name, "flaskdesk.log")
        config = type(
            "LoggingTestConfig",
            (TestConfig,),
            {"LOG_TO_FILE": True, "LOG_FILE": self.log_file},
        )
        self.app = create_app(config)
        # En tests, Flask propage les exceptions : on active la page 500
        self.app.config["PROPAGATE_EXCEPTIONS"] = False
        self.ctx = self.app.app_context()
        self.ctx.push()
        db.create_all()
        self.client = self.app.test_client()

        self.karim = self._create_user("karim")
        self.salma = self._create_user("salma")
        self.t_salma = Ticket(
            title="Demande de Salma",
            description="Description de la demande de Salma.",
            created_by_id=self.salma.id,
        )
        db.session.add(self.t_salma)
        db.session.commit()

        app = self.app

        @app.route("/_test/boom")
        def _boom():
            raise RuntimeError("Boom test")

        @app.route("/_test/boom_db")
        def _boom_db():
            db.session.add(
                Ticket(
                    title="Fantome",
                    description="Ne doit pas être enregistrée.",
                    created_by_id=self.karim.id,
                )
            )
            db.session.flush()
            raise RuntimeError("Boom base")

    def _create_user(self, username):
        user = User(
            username=username,
            email=f"{username}@example.com",
            role=ROLE_USER,
        )
        user.set_password("motdepasse1")
        db.session.add(user)
        db.session.commit()
        return user

    def _login(self, username):
        return self.client.post(
            "/auth/login",
            data={"username": username, "password": "motdepasse1"},
        )

    def _read_log(self):
        with open(self.log_file, encoding="utf-8") as fichier:
            return fichier.read()

    def tearDown(self):
        # Le logger Flask est partagé : retirer le handler du test
        for handler in list(self.app.logger.handlers):
            if isinstance(handler, RotatingFileHandler):
                self.app.logger.removeHandler(handler)
                handler.close()
        db.session.remove()
        db.drop_all()
        self.ctx.pop()
        self.tmpdir.cleanup()

    # --- Page 404 ---

    def test_page_404_url_inconnue(self):
        """Une URL inconnue rend la page 404 avec le gabarit de base."""
        resp = self.client.get("/page-inexistante")
        self.assertEqual(resp.status_code, 404)
        self.assertIn("404 — Page introuvable".encode(), resp.data)
        self.assertIn(b"navbar", resp.data)
        self.assertIn("Retour à l'accueil".encode(), resp.data)

    def test_page_404_demande_inexistante(self):
        """Un identifiant de demande inconnu rend la page 404 (ch.7.3)."""
        self._login("karim")
        resp = self.client.get("/tickets/9999")
        self.assertEqual(resp.status_code, 404)
        self.assertIn("404 — Page introuvable".encode(), resp.data)

    def test_404_enregistre_dans_le_journal(self):
        """La page 404 est notée au niveau WARNING dans le fichier."""
        self.client.get("/page-inexistante")
        contenu = self._read_log()
        self.assertIn("WARNING: 404 : page introuvable /page-inexistante", contenu)

    # --- Page 403 ---

    def test_403_enregistre_dans_le_journal(self):
        """Un accès refusé est noté au niveau WARNING dans le fichier."""
        self._login("karim")
        resp = self.client.get(f"/tickets/{self.t_salma.id}")
        self.assertEqual(resp.status_code, 403)
        self.assertIn("403 — Accès refusé".encode(), resp.data)
        contenu = self._read_log()
        self.assertIn("WARNING: 403 : accès refusé sur", contenu)
        self.assertIn(f"/tickets/{self.t_salma.id}", contenu)

    # --- Page 500 ---

    def test_page_500_affiche_le_gabarit(self):
        """Une exception non gérée rend la page 500, pas la trace."""
        resp = self.client.get("/_test/boom")
        self.assertEqual(resp.status_code, 500)
        self.assertIn("500 — Erreur interne".encode(), resp.data)
        self.assertIn(b"navbar", resp.data)
        self.assertNotIn(b"Boom test", resp.data)
        self.assertNotIn(b"Traceback", resp.data)

    def test_500_rollback_la_session(self):
        """La page 500 annule la transaction en cours (ch.7.3)."""
        resp = self.client.get("/_test/boom_db")
        self.assertEqual(resp.status_code, 500)
        self.assertIsNone(Ticket.query.filter_by(title="Fantome").first())
        # La session reste utilisable après le rollback
        self.assertEqual(Ticket.query.count(), 1)

    def test_500_enregistre_l_erreur_dans_le_journal(self):
        """L'erreur interne et sa cause sont écrites au niveau ERROR."""
        self.client.get("/_test/boom")
        contenu = self._read_log()
        self.assertIn("ERROR: Erreur serveur : Boom test", contenu)

    # --- Configuration du journal ---

    def test_journal_fichier_rotatif(self):
        """Le journal utilise RotatingFileHandler (10 Ko, 10 sauvegardes)."""
        handlers = [
            h
            for h in self.app.logger.handlers
            if isinstance(h, RotatingFileHandler)
        ]
        self.assertEqual(len(handlers), 1)
        self.assertEqual(handlers[0].maxBytes, 10240)
        self.assertEqual(handlers[0].backupCount, 10)
        self.assertEqual(handlers[0].level, logging.INFO)

    def test_journal_demarrage_et_format(self):
        """Le démarrage est journalisé avec date, niveau et source."""
        self.assertTrue(os.path.isfile(self.log_file))
        contenu = self._read_log()
        self.assertIn("INFO: Démarrage de FlaskDesk", contenu)
        self.assertIn("[in ", contenu)

    def test_journal_desactive_pour_les_tests(self):
        """Avec TestConfig, aucun handler fichier n'est ajouté au logger."""
        avant = [
            h
            for h in self.app.logger.handlers
            if isinstance(h, RotatingFileHandler)
        ]
        app = create_app(TestConfig)
        apres = [
            h
            for h in app.logger.handlers
            if isinstance(h, RotatingFileHandler)
        ]
        self.assertEqual(len(apres), len(avant))


if __name__ == "__main__":
    unittest.main()
