# FlaskDesk — gestion des demandes (tickets) et des documents

Mini-projet du module **Programmation Web avec Python** (INGTA2-S1, M.F. HMIDA).

Application Flask : API REST sécurisée par JWT, espace web avec sessions
Flask-Login, rôles (admin, agent, utilisateur), pièces jointes, interface
d'administration Flask-Admin, tableau de bord statistique, pages d'erreur
et journaux.

## Sommaire

- [Pile technique](#pile-technique)
- [Structure du projet](#structure-du-projet)
- [Installation](#installation)
- [Authentification et rôles](#authentification-et-rôles)
- [Demandes et pièces jointes (web)](#demandes-et-pièces-jointes-web)
- [API REST](#api-rest)
- [Administration (Flask-Admin)](#administration-flask-admin)
- [Tableau de bord](#tableau-de-bord)
- [Erreurs et journaux](#erreurs-et-journaux)
- [Tests](#tests)
- [Écarts connus par rapport aux PDF du cours](#écarts-connus-par-rapport-aux-pdf-du-cours)

## Pile technique

| Élément | Choix | Source cours |
| --- | --- | --- |
| Framework | Flask 3.1.3 (factory + blueprints) | Mega-Tutorial ch.15 |
| Base de données | MySQL 8 + PyMySQL (SQLAlchemy / Flask-Migrate) | TD1, w2, ch.4, ch.19 |
| Interface | Flask-Bootstrap 3.3.7.1 (Bootstrap 3) | Mega-Tutorial ch.11 |
| Formulaires | Flask-WTF + WTForms + email-validator | ch.3, w3_Sécurité avec Flask |
| Sessions web | Flask-Login | ch.5 |
| API REST | Flask-RESTful + Flask-JWT-Extended | w2, w3_Sécuriser les API-REST |
| E-mails | Flask-Mail | w4, ch.10 |
| Uploads | Flask-Reuploaded (remplace Flask-Uploads) | TD3 |
| Administration | Flask-Admin 1.6.1 (`template_mode='bootstrap3'`) | TD2 |
| Traductions | Flask-Babel | TD2, ch.13 |
| Tests | unittest (stdlib) | ch.8, ch.15 |

## Structure du projet

```text
app/
  __init__.py        factory create_app(), journal rotatif
  extensions.py      db, migrate, login_manager, csrf, jwt, mail, bootstrap, babel
  models/            User, Ticket, Attachment, Comment, ActivityLog
  auth/              inscription, connexion, déconnexion, reset mot de passe
  forms/             formulaires Flask-WTF (auth, tickets)
  tickets/           CRUD des demandes et pièces jointes (web)
  dashboard/         tableau de bord : routes.py et stats.py (GROUP BY)
  admin/             vues Flask-Admin sécurisées (utilisateurs, demandes)
  api/               API REST : tokens JWT, utilisateurs, demandes, erreurs JSON
  errors/            gestionnaires 403, 404, 413, 500
  templates/         gabarits Jinja2 (base.html, _navbar.html, ...)
  static/css/        style.css
  uploads.py         configuration Flask-Reuploaded et suppression des fichiers
  email.py           envoi d'e-mails asynchrone (thread)
  permissions.py     matrice des autorisations
config.py            Config (MySQL, JWT, mail, uploads, logs) et TestConfig
run.py               point d'entrée de développement
seed.py              jeu de données fictif (5 comptes, 6 demandes)
docker-compose.yaml  service MySQL 8
migrations/          Flask-Migrate (migration initiale)
tests/               tests unittest (158 tests)
docs/FlaskDesk_API.postman_collection.json  collection Postman de l'API
```

## Installation

```bash
python -m venv venv
venv\Scripts\activate            # Windows
pip install -r requirements.txt
copy .env.example .env           # puis remplacer les secrets
```

### Base de données MySQL

```bash
docker compose up -d mysql
```

La base `flaskdesk` et l'utilisateur `flaskdesk_user` sont créés par le
conteneur. Vérifier la santé du conteneur : `docker compose ps`.

### Variables d'environnement

Toutes les variables sont décrites dans `.env.example`. Le fichier `.env`
n'est jamais commité (`SECRET_KEY`, `JWT_SECRET_KEY`, accès MySQL, e-mail,
journalisation). Les tests utilisent `TestConfig` (SQLite en mémoire, CSRF
désactivé, e-mails capturés en mémoire, journal fichier désactivé) : aucun
réglage MySQL n'est nécessaire pour lancer les tests.

### Migrations et données de démonstration

```bash
flask --app run.py db upgrade
python seed.py
```

Comptes de démonstration créés par `seed.py` (données fictives, mot de passe
`SEED_PASSWORD`, par défaut `flaskdesk123`) :

| Rôle | Nom d'utilisateur | E-mail |
| --- | --- | --- |
| admin | `admin` | `admin@flaskdesk.local` |
| agent | `agent_nadia` | `agent.nadia@flaskdesk.local` |
| agent | `agent_youssef` | `agent.youssef@flaskdesk.local` |
| utilisateur | `user_karim` | `user.karim@flaskdesk.local` |
| utilisateur | `user_salma` | `user.salma@flaskdesk.local` |

Le script est idempotent : il ne recrée pas les enregistrements existants.

### Démarrage

```bash
flask --app run.py run --debug
```

## Authentification et rôles

### Web (sessions Flask-Login)

| URL | Méthode | Rôle | Rôle requis |
| --- | --- | --- | --- |
| `/auth/register` | GET, POST | crée un compte `user` (mot de passe ≥ 8 caractères, e-mail en minuscules) | public |
| `/auth/login` | GET, POST | ouvre la session ; refuse un compte désactivé ; honore un `next` relatif seulement | public |
| `/auth/logout` | GET | ferme la session | connecté |
| `/auth/reset_password_request` | GET, POST | envoie un lien de réinitialisation si l'e-mail existe (même message dans les deux cas) | public |
| `/auth/reset_password/<token>` | GET, POST | change le mot de passe avec un jeton JWT signé valable 10 minutes | public |

Les mots de passe sont hachés avec Werkzeug (`generate_password_hash`).
L'e-mail de réinitialisation part dans un thread d'arrière-plan (Flask-Mail).
Un jeton invalide ou expiré redirige vers la demande de réinitialisation.

### Matrice des permissions (`app/permissions.py`)

| Rôle | Consultation | Contenu (titre, description, priorité) | Statut / affectation | Suppression |
| --- | --- | --- | --- | --- |
| `user` | ses demandes | ses demandes | non | non |
| `agent` | toutes les demandes | non | toutes les demandes | non |
| `admin` | toutes les demandes | toutes les demandes | toutes les demandes | oui |

Pièces jointes : l'ajout suit la consultation ; la suppression est réservée
à l'admin ou à l'auteur du dépôt.

Le décorateur `roles_required(*roles)` renvoie vers `/auth/login` pour un
visiteur et HTTP 403 pour un rôle non autorisé.

## Demandes et pièces jointes (web)

| URL | Méthode | Accès | Description |
| --- | --- | --- | --- |
| `/` | GET | public | présentation ou tableau de bord si connecté |
| `/tickets/` | GET | connecté | liste paginée et filtrée (`q`, `status`, `priority`, `page`) |
| `/tickets/new` | GET, POST | connecté | création d'une demande (`En attente`, auteur = utilisateur connecté) |
| `/tickets/<id>` | GET | consultation | détail, pièces jointes, historique, actions |
| `/tickets/<id>/edit` | GET, POST | contenu | modification du contenu |
| `/tickets/<id>/status` | POST | statut | changement de statut (agent, admin) |
| `/tickets/<id>/assign` | POST | statut | affectation à un agent actif ou désaffectation |
| `/tickets/<id>/delete` | POST | admin | suppression de la demande et de ses fichiers |
| `/tickets/<id>/attachments` | POST | consultation | dépôt d'une pièce jointe |
| `/tickets/<id>/attachments/<aid>/download` | GET | consultation | téléchargement protégé |
| `/tickets/<id>/attachments/<aid>/delete` | POST | admin ou déposant | suppression d'une pièce jointe |

Statuts : `En attente`, `En cours`, `Résolue`, `Refusée`.
Priorités : `Basse`, `Moyenne`, `Haute`.
Pagination : `TICKETS_PER_PAGE` (10 demandes par défaut).

### Pièces jointes

- Extensions acceptées : documents, images, `zip`, `txt`, `csv` (TD3).
- Taille maximale : `MAX_CONTENT_LENGTH` (10 Mo par défaut) ; au-delà,
  page 413.
- Le fichier est enregistré sous un nom unique généré ; le nom d'origine est
  conservé pour l'affichage uniquement.
- Téléchargement protégé par la matrice de consultation ; la suppression
  refuse de sortir du dossier `uploads` (chemin contrôlé).
- La suppression d'une demande efface ses fichiers, commentaires et
  historique (`cascade`).

## API REST

Base : `/api`. Réponses JSON ; les erreurs utilisent la clé `message`.
L'API est exemptée de CSRF (aucun cookie de session : jeton Bearer).

| Méthode | URL | Accès | Description |
| --- | --- | --- | --- |
| GET | `/api/health` | public | état de l'application |
| POST | `/api/token` | public | connexion e-mail + mot de passe ; renvoie `access_token` et `refresh_token` |
| POST | `/api/refresh` | refresh token | nouveau jeton d'accès (non frais) |
| POST | `/api/revoke` | access token | révoque le jeton courant (liste noire `black_list`) |
| GET | `/api/me` | authentifié | profil complet de l'utilisateur courant |
| POST | `/api/users` | public | inscription ; rôle `user` imposé |
| GET | `/api/users` | admin | liste des utilisateurs |
| GET | `/api/users/<id>` | authentifié | profil complet pour soi ou l'admin, sinon `id` et `username` |
| GET | `/api/tickets` | authentifié | liste filtrée et paginée (`status`, `priority`, `q`, `page`, `per_page` borné 1–100) |
| POST | `/api/tickets` | authentifié | création d'une demande (`En attente`) |
| GET | `/api/tickets/<id>` | consultation | détail d'une demande |
| PUT | `/api/tickets/<id>` | selon champs | contenu : auteur ou admin ; `status`/`assigned_to` : agent ou admin |
| DELETE | `/api/tickets/<id>` | admin | suppression (204) |

Authentification : en-tête `Authorization: Bearer <jeton>`. L'identité JWT
est stockée en chaîne (`str(user.id)`), avec les revendications `username`
et `role`. Durées par défaut : 15 minutes pour l'accès, 30 jours pour
l'actualisation (`JWT_ACCESS_TOKEN_EXPIRES_MINUTES`,
`JWT_REFRESH_TOKEN_EXPIRES_DAYS`). Un compte désactivé ou supprimé perd
l'accès même avec un jeton valide. La liste noire est en mémoire : elle est
vidée au redémarrage du serveur.

Codes utiles : 400 validation, 401 jeton manquant/expiré/révoqué ou compte
désactivé, 403 rôle ou propriété, 404 ressource inconnue (JSON sous `/api`),
422 jeton malformé ou mauvais type.

Collection Postman : `docs/FlaskDesk_API.postman_collection.json`
(variables `base_url`, `access_token`, `refresh_token`, `ticket_id`,
`user_id`, `agent_id`). Elle a été validée comme JSON et vérifiée par les
tests de l'API, mais n'a pas été exécutée dans Postman.

## Administration (Flask-Admin)

L'interface est réservée au rôle admin : un visiteur non connecté est
redirigé vers `/auth/login`, un agent ou un utilisateur reçoit HTTP 403.

| URL | Vue | Colonnes de la liste | Champs du formulaire |
| --- | --- | --- | --- |
| `/admin/` | Accueil | — | — |
| `/admin/user/` | Utilisateurs | id, username, email, role, is_active, created_at | username, email, role, is_active, photo, nouveau mot de passe (haché, min. 8 caractères) |
| `/admin/ticket/` | Demandes | id, title, status, priority, creator, agent, created_at | title, description, status, priority, creator, agent |

Recherche : utilisateurs par nom ou e-mail, demandes par titre ou description.
Filtres : rôle et actif pour les utilisateurs ; statut, priorité et date pour
les demandes. Le hachage du mot de passe n'est jamais affiché ni éditable.
Un admin ne peut pas supprimer son propre compte.

## Tableau de bord

La page d'accueil `/` présente l'application aux visiteurs et affiche le
tableau de bord aux utilisateurs connectés. Les statistiques sont calculées
par des requêtes d'agrégation SQL (`func.count(...).label(...)` et
`group_by(...)`, règle d'or SQL) dans `app/dashboard/stats.py` :

| Bloc | Requête | Périmètre |
| --- | --- | --- |
| Compteurs | total, en attente, en cours, résolues | demandes visibles |
| Demandes par statut | `GROUP BY tickets.status` | demandes visibles |
| Demandes par priorité | `GROUP BY tickets.priority` | demandes visibles |
| Utilisateurs par rôle | `GROUP BY users.role` | admin uniquement |
| Activité récente | 5 dernières `activity_logs` | agent/admin : toutes ; user : les siennes |

Les demandes visibles suivent la matrice des permissions : un utilisateur
voit ses demandes, un agent ou un admin voit toutes les demandes.

## Erreurs et journaux

| Code | Page | Cas |
| --- | --- | --- |
| 403 | `errors/403.html` | rôle ou propriété insuffisants (matrice des permissions) |
| 404 | `errors/404.html` | URL ou ressource inexistante (JSON sous `/api`) |
| 413 | `errors/413.html` | fichier plus gros que `MAX_CONTENT_LENGTH` |
| 500 | `errors/500.html` | erreur interne : la session SQLAlchemy est annulée (`db.session.rollback()`) |

Hors mode debug, l'application écrit ses journaux dans `logs/flaskdesk.log`
avec un fichier rotatif (`RotatingFileHandler`, 10 Ko, 10 sauvegardes,
niveau `INFO`). Les accès refusés (403) et pages introuvables (404) sont
notés en `WARNING`, les erreurs serveur (500) en `ERROR`. Variables :
`LOG_TO_FILE`, `LOG_FILE`, `LOG_LEVEL` (voir `.env.example`). Le dossier
`logs/` n'est jamais commité.

## Tests

```bash
python -m unittest discover -s tests -v
```

158 tests unittest, sur SQLite en mémoire (`TestConfig`) :

| Fichier | Tests | Contenu |
| --- | --- | --- |
| `tests/test_auth.py` | 12 | inscription, connexion, déconnexion, hachage, réinitialisation, e-mail asynchrone |
| `tests/test_roles.py` | 13 | `roles_required`, page 403, matrice des permissions, accès admin |
| `tests/test_tickets.py` | 25 | liste, filtres, pagination, création, modification, statut, affectation, suppression, cascade |
| `tests/test_attachments.py` | 19 | upload, types autorisés/refusés, téléchargement protégé, suppression, 413 |
| `tests/test_api.py` | 29 | jetons JWT, refresh, revoke, `/me`, utilisateurs, demandes, permissions |
| `tests/test_admin.py` | 15 | contrôle d'accès Flask-Admin, colonnes, champs, hachage, filtres |
| `tests/test_dashboard.py` | 12 | requêtes `GROUP BY`, totaux et parts, périmètre par rôle, activité récente, état vide |
| `tests/test_errors.py` | 10 | pages 404/500, rollback, journal rotatif, niveaux de log |
| `tests/test_complements.py` | 23 | cas limites : modèles, permissions, auth, XSS, uploads, API (jeton expiré, compte désactivé, 404 JSON) |

Les tests ciblés s'exécutent avec, par exemple :
`python -m unittest tests.test_api -v`.

La base MySQL réelle a été vérifiée avec des contrôles ponctuels (comptes du
seed, pages admin, dashboard, erreurs et journaux) via le client de test de
Flask ; les pages n'ont pas été vérifiées dans un navigateur.

## Écarts connus par rapport aux PDF du cours

- **Flask-Uploads** : le paquet d'origine n'est plus maintenu. Installation de
  **Flask-Reuploaded 1.6.0**, compatible, avec la même API
  (`UploadSet`, `configure_uploads`, `IMAGES`, `UploadNotAllowed`) — cf. TD3.
- **Flask-Bootstrap 3.3.7.1** : dernier paquet publié. Testé avec Flask 3.1.3
  et WTForms 3.3.2 ; `bootstrap/base.html` et `wtf.quick_form` fonctionnent.
- **Flask-Admin 1.6.1** : la version 2.2.1 supprime le paramètre
  `template_mode` utilisé dans TD2 (`Admin(app, template_mode='bootstrap3')`).
  Version épinglée à 1.6.1, testée avec Flask 3.1.3 et Flask-Babel 4.0.0.
  Le validateur `Unique` de Flask-Admin 1.6.1 fournit `field_flags` sous forme
  de tuple, alors que WTForms 3.3 attend un dictionnaire : un correctif de
  compatibilité est appliqué au chargement de `app/admin/views.py`.
- **MySQL 8** : l'authentification `caching_sha2_password` exige le paquet
  `cryptography` avec PyMySQL. Il est épinglé dans `requirements.txt`.
- **API obsolètes du cours** : les corrections sont appliquées et commentées
  dans le code : `paginate(page=..., per_page=...)` avec arguments nommés,
  `db.session.get(...)` au lieu de `Query.get()`, identité JWT en chaîne,
  Flask-Babel 4 (`locale_selector` au lieu de `@babel.localeselector`),
  `urllib.parse.urlsplit` au lieu de `werkzeug.urls.url_parse` supprimé, et
  PyJWT 2.x dont `jwt.encode()` renvoie déjà une chaîne (plus de
  `.decode('utf-8')`).
- **Notifications d'erreur par e-mail (ch.7.4)** : le `SMTPHandler` du cours
  n'est pas activé ; les erreurs 500 sont écrites dans le journal fichier
  (`logs/flaskdesk.log`). L'envoi d'e-mails reste utilisé pour la
  réinitialisation des mots de passe.
- **Flask-User** : cité dans l'énoncé du mini-projet mais absent des PDF du
  cours. Non utilisé ; remplacé par Flask-Login + contrôle de rôles maison.
- **Flask-Talisman, pytest, Flask-Bcrypt, psycopg2** : retirés sur décision de
  l'étudiant (non retenus dans le cahier des charges).
