"""Tests unittest des rôles et des autorisations (cf. Mega-Tutorial ch.15.4).

Lancer : python -m unittest discover -s tests -v
"""

import unittest

from app import create_app
from app.auth.decorators import roles_required
from app.extensions import db
from app.models import (
    ROLE_ADMIN,
    ROLE_AGENT,
    ROLE_USER,
    Ticket,
    User,
)
from app.permissions import (
    can_assign_ticket,
    can_change_status,
    can_edit_ticket,
    can_manage_ticket,
    can_view_ticket,
)
from config import TestConfig


class RolesTestCase(unittest.TestCase):
    """Décorateur roles_required, page 403 et matrice par propriété."""

    def setUp(self):
        self.app = create_app(TestConfig)
        self.ctx = self.app.app_context()
        self.ctx.push()
        db.create_all()
        self.client = self.app.test_client()

        self.admin = self._create_user("admin1", ROLE_ADMIN)
        self.agent = self._create_user("agent1", ROLE_AGENT)
        self.karim = self._create_user("karim", ROLE_USER)
        self.salma = self._create_user("salma", ROLE_USER)

        self.ticket_karim = Ticket(
            title="Demande de Karim",
            description="Description de la demande de Karim.",
            created_by_id=self.karim.id,
            assigned_to_id=self.agent.id,
        )
        self.ticket_salma = Ticket(
            title="Demande de Salma",
            description="Description de la demande de Salma.",
            created_by_id=self.salma.id,
        )
        db.session.add_all([self.ticket_karim, self.ticket_salma])
        db.session.commit()

        # Route de test pour vérifier roles_required avec plusieurs rôles.
        app = self.app

        @app.route("/_test/agents")
        @roles_required(ROLE_ADMIN, ROLE_AGENT)
        def _agents_only():
            return "espace agents"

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

    def _login(self, username):
        return self.client.post(
            "/auth/login",
            data={"username": username, "password": "motdepasse1"},
        )

    def tearDown(self):
        db.session.remove()
        db.drop_all()
        self.ctx.pop()

    # --- Décorateur roles_required ---

    def test_roles_required_anonyme_redirige_vers_login(self):
        """Un visiteur non connecté est envoyé vers la connexion (ch.5.7)."""
        resp = self.client.get("/_test/agents")
        self.assertEqual(resp.status_code, 302)
        self.assertIn("/auth/login", resp.headers["Location"])

    def test_roles_required_refuse_role_non_autorise(self):
        """Un rôle absent de la liste reçoit la page 403 (ch.23.7)."""
        self._login("karim")
        resp = self.client.get("/_test/agents")
        self.assertEqual(resp.status_code, 403)
        self.assertIn("Accès refusé".encode(), resp.data)

    def test_roles_required_autorise_les_roles_listes(self):
        """Agent et admin accèdent à la route, chacun avec son rôle."""
        for username in ("agent1", "admin1"):
            self._login(username)
            resp = self.client.get("/_test/agents")
            self.assertEqual(resp.status_code, 200)
            self.assertIn(b"espace agents", resp.data)
            self.client.get("/auth/logout")

    # --- Page 403 et interface d'administration ---

    def test_page_403_affiche_le_gabarit(self):
        """La page 403 étend base.html et garde le code HTTP 403."""
        self._login("karim")
        resp = self.client.get(
            f"/tickets/{self.ticket_salma.id}"
        )
        self.assertEqual(resp.status_code, 403)
        self.assertIn(b"403", resp.data)
        self.assertIn("Accès refusé".encode(), resp.data)
        self.assertIn(b"navbar", resp.data)

    def test_admin_interface_reservee_au_role_admin(self):
        """Flask-Admin : anonyme 302, agent/user 403, admin 200 (TD2)."""
        resp = self.client.get("/admin/")
        self.assertEqual(resp.status_code, 302)
        self.assertIn("/auth/login", resp.headers["Location"])

        for username in ("agent1", "karim"):
            self._login(username)
            resp = self.client.get("/admin/")
            self.assertEqual(resp.status_code, 403)
            self.client.get("/auth/logout")

        self._login("admin1")
        resp = self.client.get("/admin/")
        self.assertEqual(resp.status_code, 200)

    # --- Protection par propriété sur /tickets/<id> ---

    def test_detail_ticket_anonyme_redirige(self):
        """Sans session, le détail d'une demande exige une connexion."""
        resp = self.client.get(f"/tickets/{self.ticket_karim.id}")
        self.assertEqual(resp.status_code, 302)
        self.assertIn("/auth/login", resp.headers["Location"])

    def test_detail_ticket_auteur_voit_sa_demande(self):
        """Un utilisateur voit le détail de sa propre demande."""
        self._login("karim")
        resp = self.client.get(f"/tickets/{self.ticket_karim.id}")
        self.assertEqual(resp.status_code, 200)
        self.assertIn("Demande de Karim".encode(), resp.data)

    def test_detail_ticket_utilisateur_refuse_celui_d_un_autre(self):
        """Un utilisateur reçoit 403 pour la demande d'un autre (ch.23.7)."""
        self._login("karim")
        resp = self.client.get(f"/tickets/{self.ticket_salma.id}")
        self.assertEqual(resp.status_code, 403)

    def test_detail_ticket_agent_et_admin_voient_tout(self):
        """Agent et admin consultent toutes les demandes."""
        for username in ("agent1", "admin1"):
            self._login(username)
            for ticket in (self.ticket_karim, self.ticket_salma):
                resp = self.client.get(f"/tickets/{ticket.id}")
                self.assertEqual(resp.status_code, 200)
            self.client.get("/auth/logout")

    def test_detail_ticket_inexistant_renvoie_404(self):
        """Un identifiant inconnu renvoie 404."""
        self._login("admin1")
        resp = self.client.get("/tickets/9999")
        self.assertEqual(resp.status_code, 404)

    # --- Matrice des permissions (fonctions pures) ---

    def test_matrice_consultation(self):
        """Consultation : user = ses demandes, agent/admin = toutes."""
        self.assertTrue(
            can_view_ticket(self.karim, self.ticket_karim)
        )
        self.assertFalse(
            can_view_ticket(self.karim, self.ticket_salma)
        )
        self.assertTrue(
            can_view_ticket(self.agent, self.ticket_salma)
        )
        self.assertTrue(
            can_view_ticket(self.admin, self.ticket_salma)
        )
        self.assertFalse(can_view_ticket(None, self.ticket_karim))

    def test_matrice_modification_contenu(self):
        """Contenu : auteur et admin ; l'agent ne modifie pas le contenu."""
        self.assertTrue(can_edit_ticket(self.karim, self.ticket_karim))
        self.assertFalse(can_edit_ticket(self.karim, self.ticket_salma))
        self.assertFalse(can_edit_ticket(self.agent, self.ticket_karim))
        self.assertTrue(can_edit_ticket(self.admin, self.ticket_salma))

    def test_matrice_statut_et_affectation(self):
        """Statut et affectation : agent et admin uniquement."""
        self.assertFalse(can_manage_ticket(self.karim))
        self.assertFalse(can_change_status(self.karim, self.ticket_karim))
        self.assertFalse(can_assign_ticket(self.karim, self.ticket_karim))
        self.assertTrue(can_manage_ticket(self.agent))
        self.assertTrue(can_change_status(self.agent, self.ticket_karim))
        self.assertTrue(can_assign_ticket(self.agent, self.ticket_karim))
        self.assertTrue(can_change_status(self.admin))
        self.assertTrue(can_assign_ticket(self.admin))


if __name__ == "__main__":
    unittest.main()
