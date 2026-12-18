"""Tests unittest du CRUD des demandes (cf. Mega-Tutorial ch.15.4).

Lancer : python -m unittest discover -s tests -v
"""

import os
import tempfile
import unittest

from app import create_app
from app.extensions import db
from app.models import (
    ROLE_ADMIN,
    ROLE_AGENT,
    ROLE_USER,
    PRIORITY_HIGH,
    PRIORITY_LOW,
    STATUS_IN_PROGRESS,
    STATUS_PENDING,
    STATUS_RESOLVED,
    ActivityLog,
    Attachment,
    Ticket,
    User,
)
from app.permissions import (
    can_delete_ticket,
    visible_tickets_query,
)
from config import TestConfig


class TicketsTestCase(unittest.TestCase):
    """Liste paginée et filtrée, création, modification, statut, affectation."""

    def setUp(self):
        self.app = create_app(TestConfig)
        self.ctx = self.app.app_context()
        self.ctx.push()
        db.create_all()
        self.client = self.app.test_client()

        self.admin = self._create_user("admin1", ROLE_ADMIN)
        self.agent = self._create_user("agent1", ROLE_AGENT)
        self.agent2 = self._create_user("agent2", ROLE_AGENT)
        self.karim = self._create_user("karim", ROLE_USER)
        self.salma = self._create_user("salma", ROLE_USER)

        self.t_karim = self._create_ticket(
            "Demande de Karim",
            created_by=self.karim,
            status=STATUS_PENDING,
            priority="Moyenne",
        )
        self.t_salma = self._create_ticket(
            "Demande de Salma",
            created_by=self.salma,
            status=STATUS_IN_PROGRESS,
            priority=PRIORITY_HIGH,
            assigned_to=self.agent,
        )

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

    def _create_ticket(
        self,
        title,
        created_by,
        status=STATUS_PENDING,
        priority=PRIORITY_LOW,
        assigned_to=None,
    ):
        ticket = Ticket(
            title=title,
            description=f"Description de {title}.",
            status=status,
            priority=priority,
            created_by_id=created_by.id,
            assigned_to_id=assigned_to.id if assigned_to else None,
        )
        db.session.add(ticket)
        db.session.commit()
        return ticket

    def _login(self, username):
        return self.client.post(
            "/auth/login",
            data={"username": username, "password": "motdepasse1"},
        )

    def tearDown(self):
        db.session.remove()
        db.drop_all()
        self.ctx.pop()

    # --- Liste, filtres et pagination ---

    def test_liste_exige_connexion(self):
        """La liste des demandes exige une session (ch.5.7)."""
        resp = self.client.get("/tickets/")
        self.assertEqual(resp.status_code, 302)
        self.assertIn("/auth/login", resp.headers["Location"])

    def test_liste_utilisateur_voit_ses_demandes(self):
        """Un utilisateur ne voit que ses propres demandes."""
        self._login("karim")
        resp = self.client.get("/tickets/")
        self.assertEqual(resp.status_code, 200)
        self.assertIn("Demande de Karim".encode(), resp.data)
        self.assertNotIn("Demande de Salma".encode(), resp.data)

    def test_liste_agent_et_admin_voient_tout(self):
        """Agent et admin voient toutes les demandes."""
        for username in ("agent1", "admin1"):
            self._login(username)
            resp = self.client.get("/tickets/")
            self.assertEqual(resp.status_code, 200)
            self.assertIn("Demande de Karim".encode(), resp.data)
            self.assertIn("Demande de Salma".encode(), resp.data)
            self.client.get("/auth/logout")

    def test_filtre_statut_et_priorite(self):
        """Les filtres GET status et priority limitent la liste."""
        self._login("admin1")
        resp = self.client.get("/tickets/?status=En+cours")
        self.assertEqual(resp.status_code, 200)
        self.assertIn("Demande de Salma".encode(), resp.data)
        self.assertNotIn("Demande de Karim".encode(), resp.data)

        resp = self.client.get("/tickets/?priority=Haute")
        self.assertIn("Demande de Salma".encode(), resp.data)
        self.assertNotIn("Demande de Karim".encode(), resp.data)

        # Valeur de filtre inconnue : ignorée, la liste reste complète
        resp = self.client.get("/tickets/?status=Inconnu&priority=Inconnue")
        self.assertEqual(resp.status_code, 200)
        self.assertIn("Demande de Karim".encode(), resp.data)
        self.assertIn("Demande de Salma".encode(), resp.data)

    def test_recherche_par_titre(self):
        """Le filtre q cherche une partie du titre (ilike)."""
        self._login("admin1")
        resp = self.client.get("/tickets/?q=Salma")
        self.assertIn("Demande de Salma".encode(), resp.data)
        self.assertNotIn("Demande de Karim".encode(), resp.data)

    def test_pagination_et_conservation_des_filtres(self):
        """La pagination découpe la liste et garde les filtres (ch.9.4-9.5)."""
        for i in range(3):
            self._create_ticket(f"Demande Karim {i}", created_by=self.karim)
        self.app.config["TICKETS_PER_PAGE"] = 2

        self._login("karim")
        resp = self.client.get("/tickets/?q=Demande")
        self.assertEqual(resp.status_code, 200)
        self.assertIn(b"page=2", resp.data)
        self.assertIn(b"q=Demande", resp.data)

        resp = self.client.get("/tickets/?q=Demande&page=2")
        self.assertEqual(resp.status_code, 200)
        # Page hors limites : liste vide mais réponse 200 (error_out=False)
        resp = self.client.get("/tickets/?page=99")
        self.assertEqual(resp.status_code, 200)
        self.assertIn("Aucune demande".encode(), resp.data)

    def test_tickets_per_page_depuis_config(self):
        """TICKETS_PER_PAGE est défini dans Config (ch.9.4, Listing 9.10)."""
        self.assertIn("TICKETS_PER_PAGE", self.app.config)

    # --- Création ---

    def test_creation_demande(self):
        """POST /tickets/new crée une demande En attente pour l'utilisateur."""
        self._login("karim")
        resp = self.client.post(
            "/tickets/new",
            data={
                "title": "Nouvelle imprimante",
                "description": "Installation d'une imprimante réseau.",
                "priority": "Haute",
            },
        )
        self.assertEqual(resp.status_code, 302)
        ticket = Ticket.query.filter_by(title="Nouvelle imprimante").first()
        self.assertIsNotNone(ticket)
        self.assertEqual(ticket.created_by_id, self.karim.id)
        self.assertEqual(ticket.status, STATUS_PENDING)
        self.assertEqual(ticket.priority, "Haute")
        self.assertIn(f"/tickets/{ticket.id}", resp.headers["Location"])

        log = ActivityLog.query.filter_by(
            ticket_id=ticket.id, action="ticket_created"
        ).first()
        self.assertIsNotNone(log)
        self.assertEqual(log.user_id, self.karim.id)

    def test_creation_formulaire_invalide(self):
        """Un formulaire incomplet est réaffiché avec les erreurs."""
        self._login("karim")
        avant = Ticket.query.count()
        resp = self.client.post(
            "/tickets/new",
            data={"title": "ab", "description": "", "priority": "Haute"},
        )
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(Ticket.query.count(), avant)
        self.assertIn(b"has-error", resp.data)

    def test_creation_exige_connexion(self):
        """Un visiteur anonyme ne crée pas de demande."""
        resp = self.client.post(
            "/tickets/new",
            data={"title": "Test", "description": "Texte", "priority": "Basse"},
        )
        self.assertEqual(resp.status_code, 302)
        self.assertIn("/auth/login", resp.headers["Location"])

    # --- Modification du contenu ---

    def test_modification_par_auteur(self):
        """L'auteur modifie le contenu de sa demande."""
        self._login("karim")
        resp = self.client.get(f"/tickets/{self.t_karim.id}/edit")
        self.assertEqual(resp.status_code, 200)
        self.assertIn("Demande de Karim".encode(), resp.data)

        resp = self.client.post(
            f"/tickets/{self.t_karim.id}/edit",
            data={
                "title": "Demande de Karim modifiée",
                "description": "Description mise à jour.",
                "priority": "Haute",
            },
        )
        self.assertEqual(resp.status_code, 302)
        db.session.refresh(self.t_karim)
        self.assertEqual(self.t_karim.title, "Demande de Karim modifiée")
        self.assertEqual(self.t_karim.priority, "Haute")
        self.assertIsNotNone(
            ActivityLog.query.filter_by(
                ticket_id=self.t_karim.id, action="ticket_updated"
            ).first()
        )

    def test_modification_refusee_autre_utilisateur(self):
        """Un utilisateur reçoit 403 pour la demande d'un autre (ch.23.7)."""
        self._login("salma")
        resp = self.client.get(f"/tickets/{self.t_karim.id}/edit")
        self.assertEqual(resp.status_code, 403)
        resp = self.client.post(
            f"/tickets/{self.t_karim.id}/edit",
            data={"title": "Pirate", "description": "Texte", "priority": "Haute"},
        )
        self.assertEqual(resp.status_code, 403)
        db.session.refresh(self.t_karim)
        self.assertEqual(self.t_karim.title, "Demande de Karim")

    def test_modification_refusee_agent(self):
        """Un agent change le statut mais pas le contenu (matrice)."""
        self._login("agent1")
        resp = self.client.get(f"/tickets/{self.t_karim.id}/edit")
        self.assertEqual(resp.status_code, 403)

    def test_modification_autorisee_admin(self):
        """L'admin modifie le contenu de toute demande."""
        self._login("admin1")
        resp = self.client.post(
            f"/tickets/{self.t_salma.id}/edit",
            data={
                "title": "Demande de Salma corrigée",
                "description": "Correction par l'admin.",
                "priority": "Basse",
            },
        )
        self.assertEqual(resp.status_code, 302)
        db.session.refresh(self.t_salma)
        self.assertEqual(self.t_salma.title, "Demande de Salma corrigée")

    # --- Statut ---

    def test_changement_statut_par_agent(self):
        """Un agent (ou admin) change le statut et journalise l'action."""
        self._login("agent1")
        resp = self.client.post(
            f"/tickets/{self.t_karim.id}/status",
            data={"status": STATUS_RESOLVED},
        )
        self.assertEqual(resp.status_code, 302)
        db.session.refresh(self.t_karim)
        self.assertEqual(self.t_karim.status, STATUS_RESOLVED)
        log = ActivityLog.query.filter_by(
            ticket_id=self.t_karim.id, action="status_changed"
        ).first()
        self.assertIsNotNone(log)
        self.assertIn("Résolue", log.description)

    def test_changement_statut_refuse_utilisateur(self):
        """Un utilisateur ne change pas le statut (matrice)."""
        self._login("karim")
        resp = self.client.post(
            f"/tickets/{self.t_karim.id}/status",
            data={"status": STATUS_RESOLVED},
        )
        self.assertEqual(resp.status_code, 403)
        db.session.refresh(self.t_karim)
        self.assertEqual(self.t_karim.status, STATUS_PENDING)

    def test_changement_statut_invalide_refuse(self):
        """Un statut hors liste est refusé par le formulaire."""
        self._login("agent1")
        resp = self.client.post(
            f"/tickets/{self.t_karim.id}/status",
            data={"status": "Inconnu"},
            follow_redirects=True,
        )
        self.assertEqual(resp.status_code, 200)
        self.assertIn("Statut invalide".encode(), resp.data)
        db.session.refresh(self.t_karim)
        self.assertEqual(self.t_karim.status, STATUS_PENDING)

    # --- Affectation ---

    def test_affectation_et_desaffectation_par_agent(self):
        """Un agent affecte la demande à un agent puis la désaffecte."""
        self._login("agent1")
        resp = self.client.post(
            f"/tickets/{self.t_karim.id}/assign",
            data={"assigned_to": self.agent2.id},
        )
        self.assertEqual(resp.status_code, 302)
        db.session.refresh(self.t_karim)
        self.assertEqual(self.t_karim.assigned_to_id, self.agent2.id)
        self.assertIsNotNone(
            ActivityLog.query.filter_by(
                ticket_id=self.t_karim.id, action="ticket_assigned"
            ).first()
        )

        resp = self.client.post(
            f"/tickets/{self.t_karim.id}/assign",
            data={"assigned_to": 0},
        )
        self.assertEqual(resp.status_code, 302)
        db.session.refresh(self.t_karim)
        self.assertIsNone(self.t_karim.assigned_to_id)
        self.assertIsNotNone(
            ActivityLog.query.filter_by(
                ticket_id=self.t_karim.id, action="ticket_unassigned"
            ).first()
        )

    def test_affectation_refusee_utilisateur(self):
        """Un utilisateur ne peut pas affecter une demande."""
        self._login("karim")
        resp = self.client.post(
            f"/tickets/{self.t_karim.id}/assign",
            data={"assigned_to": self.agent.id},
        )
        self.assertEqual(resp.status_code, 403)
        db.session.refresh(self.t_karim)
        self.assertIsNone(self.t_karim.assigned_to_id)

    def test_affectation_cible_non_agent_refusee(self):
        """La cible d'une affectation doit avoir le rôle agent."""
        self._login("agent1")
        resp = self.client.post(
            f"/tickets/{self.t_karim.id}/assign",
            data={"assigned_to": self.salma.id},
            follow_redirects=True,
        )
        self.assertEqual(resp.status_code, 200)
        self.assertIn("Agent invalide".encode(), resp.data)
        db.session.refresh(self.t_karim)
        self.assertIsNone(self.t_karim.assigned_to_id)

    def test_detail_ticket_utilisateur_refuse_celui_d_un_autre(self):
        """Un utilisateur reçoit 403 pour la demande d'un autre."""
        self._login("karim")
        resp = self.client.get(f"/tickets/{self.t_salma.id}")
        self.assertEqual(resp.status_code, 403)

    # --- Suppression ---

    def test_suppression_par_admin(self):
        """L'admin supprime une demande et son historique (cascade)."""
        ticket_id = self.t_karim.id
        db.session.add(
            ActivityLog(
                action="ticket_created",
                description="Test",
                user_id=self.karim.id,
                ticket_id=ticket_id,
            )
        )
        db.session.commit()

        self._login("admin1")
        resp = self.client.post(f"/tickets/{ticket_id}/delete")
        self.assertEqual(resp.status_code, 302)
        self.assertIn("/tickets/", resp.headers["Location"])
        self.assertIsNone(db.session.get(Ticket, ticket_id))
        self.assertEqual(
            ActivityLog.query.filter_by(ticket_id=ticket_id).count(), 0
        )

    def test_suppression_refusee_agent_utilisateur_et_anonyme(self):
        """Seul l'admin supprime : agent et utilisateur reçoivent 403."""
        resp = self.client.post(f"/tickets/{self.t_karim.id}/delete")
        self.assertEqual(resp.status_code, 302)
        self.assertIn("/auth/login", resp.headers["Location"])

        for username in ("agent1", "karim"):
            self._login(username)
            resp = self.client.post(f"/tickets/{self.t_karim.id}/delete")
            self.assertEqual(resp.status_code, 403)
            self.client.get("/auth/logout")

        self.assertIsNotNone(db.session.get(Ticket, self.t_karim.id))

    def test_suppression_retire_les_fichiers_joints(self):
        """La suppression d'une demande efface aussi ses fichiers uploads."""
        with tempfile.TemporaryDirectory() as dossier:
            self.app.config["UPLOAD_FOLDER"] = dossier
            chemin = os.path.join(dossier, "fichier.txt")
            with open(chemin, "w", encoding="utf-8") as fichier:
                fichier.write("contenu")
            db.session.add(
                Attachment(
                    filename="fichier.txt",
                    stored_filename="fichier-unique.txt",
                    file_path="fichier.txt",
                    file_size=7,
                    ticket_id=self.t_karim.id,
                    uploaded_by_id=self.karim.id,
                )
            )
            db.session.commit()

            self._login("admin1")
            resp = self.client.post(
                f"/tickets/{self.t_karim.id}/delete"
            )
            self.assertEqual(resp.status_code, 302)
            self.assertFalse(os.path.exists(chemin))

    # --- Fonctions de permission ---

    def test_droit_de_suppression_et_requete_visible(self):
        """can_delete_ticket et visible_tickets_query suivent la matrice."""
        self.assertTrue(can_delete_ticket(self.admin))
        self.assertFalse(can_delete_ticket(self.agent))
        self.assertFalse(can_delete_ticket(self.karim))
        self.assertFalse(can_delete_ticket(None))

        self.assertEqual(
            visible_tickets_query(Ticket.query, self.karim).count(), 1
        )
        self.assertEqual(
            visible_tickets_query(Ticket.query, self.agent).count(), 2
        )
        self.assertEqual(
            visible_tickets_query(Ticket.query, self.admin).count(), 2
        )
        self.assertEqual(
            visible_tickets_query(Ticket.query, None).count(), 0
        )


if __name__ == "__main__":
    unittest.main()
