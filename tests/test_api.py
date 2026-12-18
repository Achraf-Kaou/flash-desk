"""Tests unittest de l'API REST Flask-RESTful + JWT (phase 7).

Sources : w2_bd_gestion_donnees-API-REST, w3_Sécuriser les API-REST,
Mega-Tutorial ch.15.4 (unittest).
Lancer : python -m unittest discover -s tests -v
"""

import io
import os
import shutil
import tempfile
import unittest

from app import create_app
from app.api.tokens import black_list
from app.extensions import db
from app.models import (
    ROLE_ADMIN,
    ROLE_AGENT,
    ROLE_USER,
    STATUS_IN_PROGRESS,
    STATUS_PENDING,
    STATUS_RESOLVED,
    ActivityLog,
    Attachment,
    Ticket,
    User,
)
from app.uploads import init_uploads
from config import TestConfig


class ApiTestCase(unittest.TestCase):
    """Tokens, /me, utilisateurs et demandes via l'API JSON."""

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
        self.agent2 = self._create_user("agent2", ROLE_AGENT)
        self.karim = self._create_user("karim", ROLE_USER)
        self.salma = self._create_user("salma", ROLE_USER)

        self.t_karim = self._create_ticket("Demande de Karim", self.karim)
        self.t_salma = self._create_ticket(
            "Demande de Salma",
            self.salma,
            status=STATUS_IN_PROGRESS,
            priority="Haute",
        )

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

    def _create_ticket(
        self,
        title,
        creator,
        status=STATUS_PENDING,
        priority="Moyenne",
        assigned_to=None,
    ):
        ticket = Ticket(
            title=title,
            description=f"Description de {title}.",
            status=status,
            priority=priority,
            created_by_id=creator.id,
            assigned_to_id=assigned_to.id if assigned_to else None,
        )
        db.session.add(ticket)
        db.session.commit()
        return ticket

    def _token(self, user, password="motdepasse1"):
        """POST /api/token et retourne le JSON."""
        return self.client.post(
            "/api/token",
            json={"email": user.email, "password": password},
        )

    def _headers(self, user, password="motdepasse1"):
        """En-tête Authorization Bearer pour un utilisateur."""
        resp = self._token(user, password)
        self.assertEqual(resp.status_code, 200)
        token = resp.get_json()["access_token"]
        return {"Authorization": f"Bearer {token}"}

    def tearDown(self):
        db.session.remove()
        db.drop_all()
        self.ctx.pop()
        shutil.rmtree(self.uploads_dir, ignore_errors=True)
        black_list.clear()

    # --- Santé et authentification JWT ---

    def test_health_public(self):
        """GET /api/health répond en JSON sans jeton."""
        resp = self.client.get("/api/health")
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.get_json()["status"], "running")

    def test_token_valide_renvoie_access_et_refresh(self):
        """POST /api/token renvoie access_token et refresh_token."""
        resp = self._token(self.karim)
        self.assertEqual(resp.status_code, 200)
        data = resp.get_json()
        self.assertTrue(data["access_token"])
        self.assertTrue(data["refresh_token"])
        self.assertEqual(data["token_type"], "Bearer")

    def test_token_mauvais_mot_de_passe_ou_email_inconnu(self):
        """Mauvais mot de passe ou e-mail inconnu : 401 JSON."""
        resp = self._token(self.karim, "mauvais")
        self.assertEqual(resp.status_code, 401)
        self.assertIn("message", resp.get_json())

        resp = self.client.post(
            "/api/token",
            json={"email": "inconnu@example.com", "password": "motdepasse1"},
        )
        self.assertEqual(resp.status_code, 401)
        self.assertIn("message", resp.get_json())

    def test_token_compte_desactive(self):
        """Un compte désactivé n'obtient pas de jeton."""
        inactif = self._create_user("inactif", ROLE_USER, active=False)
        resp = self._token(inactif)
        self.assertEqual(resp.status_code, 401)

    def test_token_corps_invalide(self):
        """Un corps JSON absent ou invalide renvoie 400."""
        resp = self.client.post("/api/token", data="pas du json")
        self.assertEqual(resp.status_code, 400)

    def test_api_exempte_du_csrf(self):
        """L'API JWT fonctionne avec CSRF actif, sans jeton CSRF (w3)."""
        self.app.config["WTF_CSRF_ENABLED"] = True
        resp = self._token(self.karim)
        self.assertEqual(resp.status_code, 200)
        headers = {
            "Authorization": f"Bearer {resp.get_json()['access_token']}"
        }
        resp = self.client.post(
            "/api/revoke", headers=headers
        )
        self.assertEqual(resp.status_code, 200)

    def test_route_protegee_sans_jeton(self):
        """Sans Authorization, l'API renvoie 401 en JSON."""
        resp = self.client.get("/api/me")
        self.assertEqual(resp.status_code, 401)
        self.assertEqual(resp.get_json()["message"], "Jeton d'accès manquant.")
        self.assertEqual(resp.content_type, "application/json")

    def test_route_protegee_jeton_invalide(self):
        """Un jeton malformé renvoie 422 en JSON."""
        resp = self.client.get(
            "/api/me", headers={"Authorization": "Bearer invalide"}
        )
        self.assertEqual(resp.status_code, 422)
        self.assertIn("message", resp.get_json())

    def test_refresh_donne_un_nouveau_jeton_acces(self):
        """POST /api/refresh avec le refresh token renvoie un access token."""
        data = self._token(self.karim).get_json()
        resp = self.client.post(
            "/api/refresh",
            headers={
                "Authorization": f"Bearer {data['refresh_token']}"
            },
        )
        self.assertEqual(resp.status_code, 200)
        nouveau = resp.get_json()["access_token"]
        self.assertTrue(nouveau)

        resp = self.client.get(
            "/api/me", headers={"Authorization": f"Bearer {nouveau}"}
        )
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.get_json()["username"], "karim")

    def test_refresh_refuse_un_access_token(self):
        """Le refresh token est obligatoire sur /api/refresh."""
        data = self._token(self.karim).get_json()
        resp = self.client.post(
            "/api/refresh",
            headers={"Authorization": f"Bearer {data['access_token']}"},
        )
        self.assertEqual(resp.status_code, 422)

    def test_access_refuse_un_refresh_token(self):
        """Un refresh token ne donne pas accès aux routes protégées."""
        data = self._token(self.karim).get_json()
        resp = self.client.get(
            "/api/me",
            headers={"Authorization": f"Bearer {data['refresh_token']}"},
        )
        self.assertEqual(resp.status_code, 422)

    def test_revoke_met_le_jeton_en_liste_noire(self):
        """POST /api/revoke invalide l'access token (liste noire jti)."""
        data = self._token(self.karim).get_json()
        headers = {"Authorization": f"Bearer {data['access_token']}"}
        self.assertEqual(self.client.get("/api/me", headers=headers).status_code, 200)

        resp = self.client.post("/api/revoke", headers=headers)
        self.assertEqual(resp.status_code, 200)
        self.assertIn("message", resp.get_json())

        resp = self.client.get("/api/me", headers=headers)
        self.assertEqual(resp.status_code, 401)
        self.assertIn("révoqué", resp.get_json()["message"])

    def test_revoke_erreur_json_meme_sans_propagation(self):
        """En mode production, un jeton révoqué renvoie 401 JSON (pas 500).

        Flask-RESTful transforme les exceptions non HTTP en 500 ; l'Api
        FlaskDeskApi relaie les erreurs JWT aux gestionnaires Flask.
        """
        self.app.config["TESTING"] = False
        self.app.config["PROPAGATE_EXCEPTIONS"] = False
        data = self._token(self.karim).get_json()
        headers = {"Authorization": f"Bearer {data['access_token']}"}
        self.assertEqual(
            self.client.post("/api/revoke", headers=headers).status_code, 200
        )
        resp = self.client.get("/api/me", headers=headers)
        self.assertEqual(resp.status_code, 401)
        self.assertEqual(resp.content_type, "application/json")
        self.assertIn("révoqué", resp.get_json()["message"])

    # --- /me et ressources utilisateurs ---

    def test_me_renvoie_le_profil_complet(self):
        """GET /api/me renvoie id, username, email, role."""
        headers = self._headers(self.karim)
        resp = self.client.get("/api/me", headers=headers)
        self.assertEqual(resp.status_code, 200)
        data = resp.get_json()
        self.assertEqual(data["id"], self.karim.id)
        self.assertEqual(data["username"], "karim")
        self.assertEqual(data["email"], "karim@example.com")
        self.assertEqual(data["role"], "user")

    def test_creation_utilisateur_public(self):
        """POST /api/users crée un compte avec le rôle user imposé."""
        resp = self.client.post(
            "/api/users",
            json={
                "username": "nouveau",
                "email": "nouveau@example.com",
                "password": "motdepasse2",
                "role": "admin",
            },
        )
        self.assertEqual(resp.status_code, 201)
        data = resp.get_json()
        self.assertEqual(data["username"], "nouveau")
        self.assertEqual(data["role"], "user")
        user = User.query.filter_by(username="nouveau").first()
        self.assertIsNotNone(user)
        self.assertEqual(user.role, ROLE_USER)
        self.assertTrue(user.check_password("motdepasse2"))

    def test_creation_utilisateur_refuse_doublons_et_invalides(self):
        """Doublons, e-mail invalide ou mot de passe court : 400."""
        base = {
            "username": "nouveau",
            "email": "nouveau@example.com",
            "password": "motdepasse2",
        }
        cas = [
            {"username": "karim", "email": "x@example.com", "password": "motdepasse2"},
            {"username": "autre", "email": "karim@example.com", "password": "motdepasse2"},
            {"username": "autre", "email": "pas-un-email", "password": "motdepasse2"},
            {"username": "autre", "email": "a@example.com", "password": "court"},
            {"username": "ab", "email": "a@example.com", "password": "motdepasse2"},
        ]
        for payload in cas:
            resp = self.client.post("/api/users", json=payload)
            self.assertEqual(resp.status_code, 400, payload)
        self.assertIsNone(User.query.filter_by(username="nouveau").first())

    def test_liste_utilisateurs_reservee_admin(self):
        """GET /api/users : 200 pour admin, 403 pour agent et user."""
        resp = self.client.get("/api/users", headers=self._headers(self.admin))
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.get_json()["total"], 5)

        for user in (self.agent, self.karim):
            resp = self.client.get("/api/users", headers=self._headers(user))
            self.assertEqual(resp.status_code, 403)

    def test_detail_utilisateur_email_prive(self):
        """GET /api/users/<id> : e-mail visible par soi et l'admin seulement."""
        headers = self._headers(self.karim)
        resp = self.client.get(
            f"/api/users/{self.karim.id}", headers=headers
        )
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.get_json()["email"], "karim@example.com")

        # Un autre utilisateur ne voit que id et username (cf. w3 §4 h)
        resp = self.client.get(
            f"/api/users/{self.salma.id}", headers=headers
        )
        self.assertEqual(resp.status_code, 200)
        data = resp.get_json()
        self.assertEqual(data, {"id": self.salma.id, "username": "salma"})

        # L'admin voit l'e-mail de tout le monde
        resp = self.client.get(
            f"/api/users/{self.salma.id}",
            headers=self._headers(self.admin),
        )
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.get_json()["email"], "salma@example.com")

        resp = self.client.get("/api/users/9999", headers=headers)
        self.assertEqual(resp.status_code, 404)

    # --- Ressources demandes ---

    def test_liste_demandes_selon_role(self):
        """GET /api/tickets : user = ses demandes, agent/admin = toutes."""
        resp = self.client.get(
            "/api/tickets", headers=self._headers(self.karim)
        )
        self.assertEqual(resp.status_code, 200)
        data = resp.get_json()
        self.assertEqual(data["meta"]["total"], 1)
        self.assertEqual(data["tickets"][0]["title"], "Demande de Karim")

        for user in (self.agent, self.admin):
            resp = self.client.get(
                "/api/tickets", headers=self._headers(user)
            )
            self.assertEqual(resp.status_code, 200)
            self.assertEqual(resp.get_json()["meta"]["total"], 2)

    def test_liste_demandes_filtres_et_pagination(self):
        """GET /api/tickets gère status, priority, q, page et per_page."""
        headers = self._headers(self.admin)
        resp = self.client.get(
            "/api/tickets?status=En+attente&priority=Moyenne", headers=headers
        )
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.get_json()["meta"]["total"], 1)

        resp = self.client.get("/api/tickets?q=Salma", headers=headers)
        self.assertEqual(resp.get_json()["meta"]["total"], 1)
        self.assertEqual(
            resp.get_json()["tickets"][0]["title"], "Demande de Salma"
        )

        resp = self.client.get(
            "/api/tickets?per_page=1&page=2", headers=headers
        )
        data = resp.get_json()
        self.assertEqual(data["meta"]["per_page"], 1)
        self.assertEqual(data["meta"]["page"], 2)
        self.assertEqual(len(data["tickets"]), 1)

    def test_creation_demande_api(self):
        """POST /api/tickets crée une demande En attente + ActivityLog."""
        headers = self._headers(self.karim)
        resp = self.client.post(
            "/api/tickets",
            headers=headers,
            json={
                "title": "Demande via API",
                "description": "Créée avec le jeton JWT.",
                "priority": "Haute",
            },
        )
        self.assertEqual(resp.status_code, 201)
        data = resp.get_json()
        self.assertEqual(data["created_by_id"], self.karim.id)
        self.assertEqual(data["status"], STATUS_PENDING)
        self.assertEqual(data["priority"], "Haute")
        self.assertIsNotNone(
            ActivityLog.query.filter_by(
                ticket_id=data["id"], action="ticket_created"
            ).first()
        )

    def test_creation_demande_validation(self):
        """Titre, description ou priorité invalides : 400."""
        headers = self._headers(self.karim)
        cas = [
            {"description": "Description valide", "priority": "Haute"},
            {"title": "ab", "description": "Description valide"},
            {"title": "Titre valide", "description": "x"},
            {"title": "Titre valide", "description": "Description", "priority": "Urgente"},
        ]
        for payload in cas:
            resp = self.client.post("/api/tickets", headers=headers, json=payload)
            self.assertEqual(resp.status_code, 400, payload)

    def test_detail_demande_controle_propriete(self):
        """GET /api/tickets/<id> : 403 pour un autre user, 200 agent/admin."""
        resp = self.client.get(
            f"/api/tickets/{self.t_karim.id}",
            headers=self._headers(self.karim),
        )
        self.assertEqual(resp.status_code, 200)

        resp = self.client.get(
            f"/api/tickets/{self.t_karim.id}",
            headers=self._headers(self.salma),
        )
        self.assertEqual(resp.status_code, 403)

        for user in (self.agent, self.admin):
            resp = self.client.get(
                f"/api/tickets/{self.t_karim.id}",
                headers=self._headers(user),
            )
            self.assertEqual(resp.status_code, 200)

        resp = self.client.get(
            "/api/tickets/9999", headers=self._headers(self.admin)
        )
        self.assertEqual(resp.status_code, 404)

    def test_modification_contenu_par_auteur_et_admin(self):
        """PUT /api/tickets/<id> : l'auteur modifie titre, description, priorité."""
        resp = self.client.put(
            f"/api/tickets/{self.t_karim.id}",
            headers=self._headers(self.karim),
            json={
                "title": "Titre API modifié",
                "description": "Nouvelle description.",
                "priority": "Haute",
            },
        )
        self.assertEqual(resp.status_code, 200)
        db.session.refresh(self.t_karim)
        self.assertEqual(self.t_karim.title, "Titre API modifié")

        resp = self.client.put(
            f"/api/tickets/{self.t_karim.id}",
            headers=self._headers(self.admin),
            json={"title": "Titre par admin"},
        )
        self.assertEqual(resp.status_code, 200)

    def test_modification_contenu_refusee_agent_et_autre_user(self):
        """Un agent ou un autre utilisateur ne modifie pas le contenu."""
        for user in (self.agent, self.salma):
            resp = self.client.put(
                f"/api/tickets/{self.t_karim.id}",
                headers=self._headers(user),
                json={"title": "Interdit"},
            )
            self.assertEqual(resp.status_code, 403)
        db.session.refresh(self.t_karim)
        self.assertEqual(self.t_karim.title, "Demande de Karim")

    def test_statut_et_affectation_par_agent(self):
        """PUT status et assigned_to : agent autorisé, user refusé."""
        resp = self.client.put(
            f"/api/tickets/{self.t_karim.id}",
            headers=self._headers(self.karim),
            json={"status": STATUS_RESOLVED},
        )
        self.assertEqual(resp.status_code, 403)

        resp = self.client.put(
            f"/api/tickets/{self.t_karim.id}",
            headers=self._headers(self.agent),
            json={"status": STATUS_IN_PROGRESS, "assigned_to": self.agent2.id},
        )
        self.assertEqual(resp.status_code, 200)
        data = resp.get_json()
        self.assertEqual(data["status"], STATUS_IN_PROGRESS)
        self.assertEqual(data["assigned_to_id"], self.agent2.id)
        self.assertEqual(data["assigned_to"], "agent2")

        # Désaffectation avec null
        resp = self.client.put(
            f"/api/tickets/{self.t_karim.id}",
            headers=self._headers(self.agent),
            json={"assigned_to": None},
        )
        self.assertEqual(resp.status_code, 200)
        self.assertIsNone(resp.get_json()["assigned_to_id"])

    def test_put_validation_et_affectation_invalide(self):
        """Priorité, statut, agent non-agent et champ inconnu : 400."""
        headers = self._headers(self.admin)
        cas = [
            {"status": "Inconnu"},
            {"priority": "Urgente"},
            {"assigned_to": self.salma.id},
            {"assigned_to": "deux"},
            {"inconnu": 1},
            {},
        ]
        for payload in cas:
            resp = self.client.put(
                f"/api/tickets/{self.t_karim.id}",
                headers=headers,
                json=payload,
            )
            self.assertEqual(resp.status_code, 400, payload)
        db.session.refresh(self.t_karim)
        self.assertEqual(self.t_karim.status, STATUS_PENDING)
        self.assertIsNone(self.t_karim.assigned_to_id)

    def test_suppression_demande_reservee_admin(self):
        """DELETE /api/tickets/<id> : 204 admin, 403 agent/user, 404 inconnu."""
        for user in (self.agent, self.karim):
            resp = self.client.delete(
                f"/api/tickets/{self.t_karim.id}",
                headers=self._headers(user),
            )
            self.assertEqual(resp.status_code, 403)

        resp = self.client.delete(
            f"/api/tickets/{self.t_karim.id}",
            headers=self._headers(self.admin),
        )
        self.assertEqual(resp.status_code, 204)
        self.assertIsNone(db.session.get(Ticket, self.t_karim.id))

        resp = self.client.delete(
            f"/api/tickets/{self.t_karim.id}",
            headers=self._headers(self.admin),
        )
        self.assertEqual(resp.status_code, 404)

    def test_suppression_demande_retire_piece_jointe(self):
        """DELETE /api/tickets/<id> supprime aussi le fichier joint."""
        chemin = os.path.join(self.uploads_dir, "fichier-api.txt")
        with open(chemin, "w", encoding="utf-8") as fichier:
            fichier.write("contenu")
        db.session.add(
            Attachment(
                filename="fichier-api.txt",
                stored_filename="fichier-api.txt",
                file_path="fichier-api.txt",
                file_size=7,
                ticket_id=self.t_karim.id,
                uploaded_by_id=self.karim.id,
            )
        )
        db.session.commit()

        resp = self.client.delete(
            f"/api/tickets/{self.t_karim.id}",
            headers=self._headers(self.admin),
        )
        self.assertEqual(resp.status_code, 204)
        self.assertFalse(os.path.exists(chemin))
        self.assertEqual(Attachment.query.count(), 0)


if __name__ == "__main__":
    unittest.main()
