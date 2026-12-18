"""Tests unittest de l'administration Flask-Admin sécurisée (phase 8).

Sources : TD2 (Flask-Admin, colonnes, champs, contrôle d'accès),
Mega-Tutorial ch.23.7 (protection des vues d'administration),
ch.5.1 (hachage des mots de passe), ch.15.4 (unittest).
Lancer : python -m unittest discover -s tests -v
"""

import unittest

from app import create_app
from app.extensions import db
from app.models import (
    ROLE_ADMIN,
    ROLE_AGENT,
    ROLE_USER,
    STATUS_IN_PROGRESS,
    STATUS_PENDING,
    Ticket,
    User,
)
from config import TestConfig


class AdminTestCase(unittest.TestCase):
    """Vues Utilisateurs et Demandes de Flask-Admin : accès, colonnes, champs."""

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

        self.t_karim = Ticket(
            title="Demande de Karim",
            description="Description de la demande de Karim.",
            status=STATUS_PENDING,
            priority="Moyenne",
            created_by_id=self.karim.id,
            assigned_to_id=self.agent.id,
        )
        self.t_salma = Ticket(
            title="Demande de Salma",
            description="Description de la demande de Salma.",
            status=STATUS_IN_PROGRESS,
            priority="Haute",
            created_by_id=self.salma.id,
        )
        db.session.add_all([self.t_karim, self.t_salma])
        db.session.commit()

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

    # --- Contrôle d'accès sur toutes les vues ---

    def test_vues_admin_anonyme_redirige_vers_login(self):
        """Sans session, chaque vue admin renvoie vers la connexion (ch.5.7)."""
        urls = (
            "/admin/",
            "/admin/user/",
            "/admin/user/new/",
            "/admin/ticket/",
            "/admin/ticket/new/",
            f"/admin/ticket/edit/?id={self.t_karim.id}",
        )
        for url in urls:
            resp = self.client.get(url)
            self.assertEqual(resp.status_code, 302, url)
            self.assertIn("/auth/login", resp.headers["Location"])

    def test_vues_admin_refuse_agent_et_utilisateur(self):
        """Agent et utilisateur reçoivent 403 sur chaque vue admin (ch.23.7)."""
        urls = (
            "/admin/",
            "/admin/user/",
            "/admin/user/new/",
            f"/admin/user/edit/?id={self.karim.id}",
            "/admin/ticket/",
            "/admin/ticket/new/",
            f"/admin/ticket/edit/?id={self.t_karim.id}",
            f"/admin/ticket/details/?id={self.t_karim.id}",
        )
        for username in ("agent1", "karim"):
            self._login(username)
            for url in urls:
                resp = self.client.get(url)
                self.assertEqual(resp.status_code, 403, (username, url))
            self.client.get("/auth/logout")

    def test_vues_admin_autorisees_pour_admin(self):
        """L'admin ouvre l'index, les listes et les formulaires."""
        self._login("admin1")
        for url in (
            "/admin/",
            "/admin/user/",
            "/admin/user/new/",
            "/admin/ticket/",
            "/admin/ticket/new/",
        ):
            resp = self.client.get(url)
            self.assertEqual(resp.status_code, 200, url)
        resp = self.client.get("/admin/")
        self.assertIn("Utilisateurs".encode(), resp.data)
        self.assertIn("Demandes".encode(), resp.data)

    # --- Vue Utilisateurs : colonnes et champs ---

    def test_liste_utilisateurs_colonnes(self):
        """La liste montre id, username, email, role, is_active, created_at."""
        self._login("admin1")
        resp = self.client.get("/admin/user/")
        self.assertEqual(resp.status_code, 200)
        for texte in ("karim", "salma", "admin1", ROLE_ADMIN, ROLE_USER):
            self.assertIn(texte.encode(), resp.data)
        # Le hachage n'est jamais exposé dans la liste
        self.assertNotIn(b"password_hash", resp.data)
        self.assertNotIn(self.karim.password_hash.encode(), resp.data)

    def test_recherche_et_filtre_utilisateurs(self):
        """La recherche par nom et le filtre par rôle sont actifs."""
        self._login("admin1")
        resp = self.client.get("/admin/user/?search=karim")
        self.assertIn("karim".encode(), resp.data)
        self.assertNotIn(b"salma@example.com", resp.data)

        resp = self.client.get("/admin/user/?filter=0&flt0_0=agent")
        self.assertEqual(resp.status_code, 200)
        self.assertIn(b"agent1@example.com", resp.data)
        self.assertNotIn(b"karim@example.com", resp.data)

    def test_formulaire_utilisateur_masque_le_hachage(self):
        """Le formulaire n'expose ni password_hash ni les relations."""
        self._login("admin1")
        resp = self.client.get(f"/admin/user/edit/?id={self.karim.id}")
        self.assertEqual(resp.status_code, 200)
        self.assertIn(b'name="new_password"', resp.data)
        self.assertNotIn(b"password_hash", resp.data)
        self.assertNotIn(b"created_tickets", resp.data)

    def test_creation_utilisateur_hache_le_mot_de_passe(self):
        """Créer un compte via Flask-Admin hache le mot de passe (ch.5.1)."""
        self._login("admin1")
        resp = self.client.post(
            "/admin/user/new/",
            data={
                "username": "nouveau",
                "email": "nouveau@example.com",
                "role": ROLE_AGENT,
                "is_active": "y",
                "new_password": "motdepasse2",
            },
            follow_redirects=False,
        )
        self.assertEqual(resp.status_code, 302)
        user = User.query.filter_by(username="nouveau").first()
        self.assertIsNotNone(user)
        self.assertEqual(user.role, ROLE_AGENT)
        self.assertTrue(user.check_password("motdepasse2"))
        self.assertNotEqual(user.password_hash, "motdepasse2")

    def test_creation_utilisateur_sans_mot_de_passe_refusee(self):
        """Sans mot de passe, la création est refusée (ValidationError)."""
        self._login("admin1")
        resp = self.client.post(
            "/admin/user/new/",
            data={
                "username": "sansmdp",
                "email": "sansmdp@example.com",
                "role": ROLE_USER,
                "is_active": "y",
                "new_password": "",
            },
        )
        self.assertEqual(resp.status_code, 200)
        self.assertIsNone(User.query.filter_by(username="sansmdp").first())

    def test_edition_utilisateur_mot_de_passe_vide_conserve_le_hachage(self):
        """Éditer un compte sans mot de passe garde le hachage existant."""
        self._login("admin1")
        ancien_hachage = self.karim.password_hash
        resp = self.client.post(
            f"/admin/user/edit/?id={self.karim.id}",
            data={
                "username": "karim",
                "email": "karim2@example.com",
                "role": ROLE_USER,
                "is_active": "y",
                "new_password": "",
            },
        )
        self.assertEqual(resp.status_code, 302)
        db.session.refresh(self.karim)
        self.assertEqual(self.karim.email, "karim2@example.com")
        self.assertEqual(self.karim.password_hash, ancien_hachage)
        self.assertTrue(self.karim.check_password("motdepasse1"))

    def test_admin_ne_supprime_pas_son_propre_compte(self):
        """L'admin connecté ne peut pas supprimer son propre compte."""
        self._login("admin1")
        resp = self.client.post(
            "/admin/user/delete/",
            data={"id": self.admin.id},
        )
        self.assertEqual(resp.status_code, 302)
        self.assertIsNotNone(db.session.get(User, self.admin.id))

    # --- Vue Demandes : colonnes et champs ---

    def test_liste_demandes_colonnes(self):
        """La liste montre titre, statut, priorité, auteur et agent."""
        self._login("admin1")
        resp = self.client.get("/admin/ticket/")
        self.assertEqual(resp.status_code, 200)
        for texte in (
            "Demande de Karim",
            "Demande de Salma",
            STATUS_PENDING,
            STATUS_IN_PROGRESS,
            "Haute",
            "karim",
            "agent1",
        ):
            self.assertIn(texte.encode(), resp.data)

    def test_filtre_demandes_par_statut(self):
        """Le filtre par statut ne garde que les demandes correspondantes."""
        self._login("admin1")
        resp = self.client.get("/admin/ticket/?filter=0&flt0_0=En+attente")
        self.assertEqual(resp.status_code, 200)
        self.assertIn("Demande de Karim".encode(), resp.data)
        self.assertNotIn("Demande de Salma".encode(), resp.data)

    def test_formulaire_demande_statuts_et_priorites_fermes(self):
        """Le formulaire propose les statuts et priorités du cahier des charges."""
        self._login("admin1")
        resp = self.client.get(f"/admin/ticket/edit/?id={self.t_karim.id}")
        self.assertEqual(resp.status_code, 200)
        self.assertIn(b'name="status"', resp.data)
        self.assertIn(b'name="priority"', resp.data)
        for statut in ("En attente", "En cours", "R\u00e9solue", "Refus\u00e9e"):
            self.assertIn(statut.encode(), resp.data)
        # Relations enfants masquées du formulaire
        self.assertNotIn(b"attachments", resp.data)

    def test_edition_demande_change_statut_et_agent(self):
        """L'admin modifie le statut et l'affectation d'une demande (TD2)."""
        self._login("admin1")
        resp = self.client.post(
            f"/admin/ticket/edit/?id={self.t_karim.id}",
            data={
                "title": "Demande de Karim",
                "description": "Description de la demande de Karim.",
                "status": "Résolue",
                "priority": "Haute",
                "creator": str(self.karim.id),
                "agent": str(self.admin.id),
            },
        )
        self.assertEqual(resp.status_code, 302)
        db.session.refresh(self.t_karim)
        self.assertEqual(self.t_karim.status, "Résolue")
        self.assertEqual(self.t_karim.priority, "Haute")
        self.assertEqual(self.t_karim.assigned_to_id, self.admin.id)

    def test_creation_demande_par_admin(self):
        """L'admin crée une demande depuis Flask-Admin."""
        self._login("admin1")
        resp = self.client.post(
            "/admin/ticket/new/",
            data={
                "title": "Demande créée en admin",
                "description": "Créée depuis l'interface d'administration.",
                "status": STATUS_PENDING,
                "priority": "Basse",
                "creator": str(self.salma.id),
                "agent": "",
            },
        )
        self.assertEqual(resp.status_code, 302)
        ticket = Ticket.query.filter_by(title="Demande créée en admin").first()
        self.assertIsNotNone(ticket)
        self.assertEqual(ticket.created_by_id, self.salma.id)
        self.assertIsNone(ticket.assigned_to_id)


if __name__ == "__main__":
    unittest.main()
