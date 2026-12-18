"""Tests unittest du tableau de bord statistique (phase 9).

Sources : presentation_groupement_sqlalchemy.pptx (group_by, func.count,
.label(), règle d'or SQL, cas vide), Examen_CD (agrégation SQLAlchemy),
Mini-projet.pdf (dashboard), Mega-Tutorial ch.8 et ch.15.4 (unittest).
Lancer : python -m unittest discover -s tests -v
"""

import unittest
from datetime import datetime, timezone

from app import create_app
from app.dashboard.stats import (
    RECENT_ACTIVITY_LIMIT,
    count_by_priority,
    count_by_status,
    count_users_by_role,
    dashboard_data,
)
from app.extensions import db
from app.models import (
    PRIORITIES,
    ROLES,
    ROLE_ADMIN,
    ROLE_AGENT,
    ROLE_USER,
    STATUSES,
    STATUS_IN_PROGRESS,
    STATUS_PENDING,
    STATUS_REJECTED,
    STATUS_RESOLVED,
    ActivityLog,
    Ticket,
    User,
)
from config import TestConfig


class DashboardTestCase(unittest.TestCase):
    """Requêtes GROUP BY et affichage du tableau de bord par rôle."""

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

        # 5 demandes : 2 de Karim, 3 de Salma
        self._create_ticket(
            "Karim attente", self.karim, STATUS_PENDING, "Moyenne"
        )
        self._create_ticket(
            "Karim résolue", self.karim, STATUS_RESOLVED, "Haute"
        )
        self._create_ticket(
            "Salma en cours", self.salma, STATUS_IN_PROGRESS, "Basse"
        )
        self._create_ticket(
            "Salma refusée", self.salma, STATUS_REJECTED, "Moyenne"
        )
        self._create_ticket(
            "Salma attente", self.salma, STATUS_PENDING, "Haute"
        )

        # 6 actions horodatées (la plus ancienne sort de la limite de 5)
        self._create_log("Action Karim 1", self.karim, 1)
        self._create_log("Action Salma 1", self.salma, 2)
        self._create_log("Action Karim 2", self.karim, 3)
        self._create_log("Action Agent 1", self.agent, 4)
        self._create_log("Action Admin 1", self.admin, 5)
        self._create_log("Action Karim 3", self.karim, 6)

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

    def _create_ticket(self, title, creator, status, priority):
        ticket = Ticket(
            title=title,
            description=f"Description de {title}.",
            status=status,
            priority=priority,
            created_by_id=creator.id,
        )
        db.session.add(ticket)
        db.session.commit()
        return ticket

    def _create_log(self, description, user, hour):
        db.session.add(
            ActivityLog(
                action="test_action",
                description=description,
                user_id=user.id,
                created_at=datetime(
                    2026, 1, 1, 10, hour, tzinfo=timezone.utc
                ),
            )
        )
        db.session.commit()

    def _login(self, username):
        return self.client.post(
            "/auth/login",
            data={"username": username, "password": "motdepasse1"},
        )

    def tearDown(self):
        db.session.remove()
        db.drop_all()
        self.ctx.pop()

    # --- Accès à la page ---

    def test_accueil_anonyme_sans_statistiques(self):
        """Un visiteur voit la présentation, sans aucune donnée."""
        resp = self.client.get("/")
        self.assertEqual(resp.status_code, 200)
        self.assertIn("Bienvenue sur FlaskDesk".encode(), resp.data)
        self.assertNotIn("<h1>Tableau de bord</h1>".encode(), resp.data)
        self.assertNotIn("Demandes par statut".encode(), resp.data)
        self.assertNotIn("Action Karim 3".encode(), resp.data)

    def test_dashboard_utilisateur_voit_les_sections(self):
        """Un utilisateur connecté voit compteurs, répartitions et activité."""
        self._login("karim")
        resp = self.client.get("/")
        self.assertEqual(resp.status_code, 200)
        for texte in (
            "Tableau de bord",
            "Demandes par statut",
            "Demandes par priorité",
            "Activité récente",
        ):
            self.assertIn(texte.encode(), resp.data)
        # La répartition des utilisateurs est réservée à l'admin
        self.assertNotIn("Utilisateurs par rôle".encode(), resp.data)

    def test_dashboard_admin_voit_utilisateurs_par_role(self):
        """L'admin voit la répartition des utilisateurs par rôle."""
        self._login("admin1")
        resp = self.client.get("/")
        self.assertEqual(resp.status_code, 200)
        self.assertIn("Utilisateurs par rôle".encode(), resp.data)
        self.assertIn("admin".encode(), resp.data)
        self.assertIn("agent".encode(), resp.data)
        self.assertIn("user".encode(), resp.data)

    def test_dashboard_agent_sans_utilisateurs_par_role(self):
        """Un agent ne voit pas la répartition des utilisateurs."""
        self._login("agent1")
        resp = self.client.get("/")
        self.assertEqual(resp.status_code, 200)
        self.assertNotIn("Utilisateurs par rôle".encode(), resp.data)

    def test_dashboard_vide_sans_erreur(self):
        """Sans demande, les compteurs valent 0 et un message s'affiche."""
        vide = self._create_user("vide", ROLE_USER)
        data = dashboard_data(vide)
        self.assertEqual(data["total_tickets"], 0)
        for row in data["status_rows"] + data["priority_rows"]:
            self.assertEqual(row["total"], 0)
            self.assertEqual(row["share"], 0)

        self._login("vide")
        resp = self.client.get("/")
        self.assertEqual(resp.status_code, 200)
        self.assertIn(
            "Aucune demande enregistrée".encode(), resp.data
        )
        self.assertIn("Aucune activité récente".encode(), resp.data)

    # --- Requêtes GROUP BY strictes ---

    def test_count_by_status_group_by(self):
        """Chaque statut est compté une fois (GROUP BY Ticket.status)."""
        rows = count_by_status(self.admin)
        self.assertEqual(
            [row["status"] for row in rows], list(STATUSES)
        )
        self.assertEqual(
            {row["status"]: row["total"] for row in rows},
            {
                STATUS_PENDING: 2,
                STATUS_IN_PROGRESS: 1,
                STATUS_RESOLVED: 1,
                STATUS_REJECTED: 1,
            },
        )
        # Règle d'or SQL : seules la colonne groupée et l'agrégat sortent
        for row in rows:
            self.assertEqual(set(row.keys()), {"status", "total"})

    def test_count_by_status_filtre_utilisateur(self):
        """Un utilisateur ne compte que ses propres demandes."""
        rows = count_by_status(self.karim)
        self.assertEqual(
            {row["status"]: row["total"] for row in rows},
            {
                STATUS_PENDING: 1,
                STATUS_IN_PROGRESS: 0,
                STATUS_RESOLVED: 1,
                STATUS_REJECTED: 0,
            },
        )

    def test_count_by_priority_group_by(self):
        """Chaque priorité est comptée une fois (GROUP BY Ticket.priority)."""
        rows = count_by_priority(self.agent)
        self.assertEqual(
            [row["priority"] for row in rows], list(PRIORITIES)
        )
        self.assertEqual(
            {row["priority"]: row["total"] for row in rows},
            {"Basse": 1, "Moyenne": 2, "Haute": 2},
        )
        for row in rows:
            self.assertEqual(set(row.keys()), {"priority", "total"})

        rows = count_by_priority(self.salma)
        self.assertEqual(
            {row["priority"]: row["total"] for row in rows},
            {"Basse": 1, "Moyenne": 1, "Haute": 1},
        )

    def test_count_users_by_role_group_by(self):
        """Chaque rôle est compté une fois (GROUP BY User.role)."""
        rows = count_users_by_role()
        self.assertEqual([row["role"] for row in rows], list(ROLES))
        self.assertEqual(
            {row["role"]: row["total"] for row in rows},
            {ROLE_ADMIN: 1, ROLE_AGENT: 1, ROLE_USER: 2},
        )
        for row in rows:
            self.assertEqual(set(row.keys()), {"role", "total"})

    # --- Totaux, parts et périmètre du tableau de bord ---

    def test_dashboard_data_totaux_et_parts(self):
        """Les compteurs et pourcentages suivent le périmètre du rôle."""
        karim_data = dashboard_data(self.karim)
        self.assertEqual(karim_data["total_tickets"], 2)
        self.assertEqual(karim_data["by_status"][STATUS_PENDING], 1)
        self.assertEqual(karim_data["by_status"][STATUS_RESOLVED], 1)
        self.assertEqual(karim_data["by_priority"]["Haute"], 1)
        self.assertEqual(karim_data["by_priority"]["Moyenne"], 1)
        parts = {
            row["status"]: row["share"]
            for row in karim_data["status_rows"]
        }
        self.assertEqual(parts[STATUS_PENDING], 50)
        self.assertEqual(parts[STATUS_RESOLVED], 50)
        self.assertEqual(parts[STATUS_IN_PROGRESS], 0)
        self.assertIsNone(karim_data["role_rows"])

        admin_data = dashboard_data(self.admin)
        self.assertEqual(admin_data["total_tickets"], 5)
        self.assertEqual(admin_data["by_status"][STATUS_PENDING], 2)
        self.assertEqual(admin_data["by_priority"]["Haute"], 2)
        self.assertEqual(admin_data["total_users"], 4)
        parts_admin = {
            row["role"]: row["share"] for row in admin_data["role_rows"]
        }
        self.assertEqual(parts_admin[ROLE_USER], 50)

    def test_activite_recente_triee_et_limitee(self):
        """Agent et admin voient les 5 dernières actions, les plus récentes."""
        for username in ("agent1", "admin1"):
            data = dashboard_data(
                self.agent if username == "agent1" else self.admin
            )
            descriptions = [
                log.description for log in data["recent_activity"]
            ]
            self.assertEqual(len(descriptions), RECENT_ACTIVITY_LIMIT)
            self.assertEqual(descriptions[0], "Action Karim 3")
            self.assertNotIn("Action Karim 1", descriptions)

    def test_activite_recente_filtree_pour_utilisateur(self):
        """Un utilisateur ne voit que ses propres actions récentes."""
        data = dashboard_data(self.karim)
        descriptions = [
            log.description for log in data["recent_activity"]
        ]
        self.assertEqual(
            descriptions,
            ["Action Karim 3", "Action Karim 2", "Action Karim 1"],
        )
        self.assertNotIn("Action Salma 1", descriptions)


if __name__ == "__main__":
    unittest.main()
