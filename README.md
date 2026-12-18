# FlaskDesk — gestion des demandes (tickets) et des documents

Mini-projet du module **Programmation Web avec Python** (INGTA2-S1, M.F. HMIDA).

Application Flask : API REST sécurisée par JWT, espace web avec sessions
Flask-Login, rôles (admin, agent, utilisateur), pièces jointes, interface
d'administration Flask-Admin et tableau de bord statistique.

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
n'est jamais commité (`SECRET_KEY`, `JWT_SECRET_KEY`, accès MySQL, e-mail).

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
| utilisateur | `user_karim` | `user.karim@flaskdesk.local` |

### Démarrage

```bash
flask --app run.py run --debug
```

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
| 404 | `errors/404.html` | URL ou ressource inexistante |
| 413 | `errors/413.html` | fichier plus gros que `MAX_CONTENT_LENGTH` |
| 500 | `errors/500.html` | erreur interne : la session SQLAlchemy est annulée (`db.session.rollback()`) |

Hors mode debug, l'application écrit ses journaux dans `logs/flaskdesk.log`
avec un fichier rotatif (`RotatingFileHandler`, 10 Ko, 10 sauvegardes,
niveau `INFO`). Les accès refusés (403) et pages introuvables (404) sont
notés en `WARNING`, les erreurs serveur (500) en `ERROR`. Variables :
`LOG_TO_FILE`, `LOG_FILE`, `LOG_LEVEL` (voir `.env.example`). Le dossier
`logs/` n'est jamais commité.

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
- **Flask-User** : cité dans l'énoncé du mini-projet mais absent des PDF du
  cours. Non utilisé ; remplacé par Flask-Login + contrôle de rôles maison.
- **Flask-Talisman, pytest, Flask-Bcrypt, psycopg2** : retirés sur décision de
  l'étudiant (non retenus dans le cahier des charges).
