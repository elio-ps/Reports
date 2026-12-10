# TP4 : comptes, connexion et droits d'accès

## Nouveaux fichiers du paquet `reports/`

| Fichier | Rôle |
|---|---|
| `access.py` | **Toutes les règles d'accès** : `admin_required` (403 si pas admin), `allowed_reports()` (sélection centralisée des signalements autorisés), `get_allowed_report_or_404()` |
| `auth.py` | Chargement du compte courant (`user_loader`), réponse aux anonymes, connexion, déconnexion |
| `admin.py` | Back-office : CRUD des clients, modification des comptes (rôle, client), activation/désactivation |
| `commands.py` | Commandes `create-client` et `create-user` (création des comptes côté serveur) |

## Modèles et migrations

- `Client` : `id`, `name` (unique, 1 à 100 caractères).
- `User` (avec `UserMixin`) : `name`, `email` (unique, enregistré en minuscules), `password_hash`, `role` (`member` ou `admin`, contrainte CHECK), `is_active`, `client_id`.
  - Contrainte `ck_user_member_has_client` : **un membre a toujours un client**. Un admin peut en avoir un ou non, et l'admin peut changer ce choix dans « Accounts ».
- `Report.client_id` : clé étrangère vers `Client`, en `ON DELETE RESTRICT`.

| Migration | Contenu |
|---|---|
| `b4d65e6869e4` | tables `client` et `user`, plus `report.client_id` **nullable** |
| *(shell)* | rattachement explicite : signalements 1, 3, 4 → Clinique des Pins ; 2, 5 → Transports Azur. Vérification : 0 signalement sans client |
| `9b5d7ea7eb18` | `report.client_id` devient **NOT NULL** |

Sauvegarde faite avant la migration : `instance/backups/reports-before-accounts.db`. Après les deux migrations, les associations aux types sont inchangées (1→Phishing, 2→Ransomware, 3→Account takeover, 4→aucun, 5→Ransomware).

## Création des comptes (contexte contrôlé côté serveur)

Il n'y a pas d'inscription publique. Le rôle et le client sont choisis par la personne qui a accès au serveur :

```bash
python -m flask --app app create-client "Clinique des Pins"
python -m flask --app app create-user --name "Alice Martin" --email alice@clinique.example.test --client "Clinique des Pins"
python -m flask --app app create-user --name "Admin Plateforme" --email admin@reports.example.test --role admin --client "Clinique des Pins"
```

Le mot de passe est demandé deux fois sans être affiché, puis passé à `generate_password_hash()`. Il n'est jamais stocké en clair (la base contient `scrypt:32768:8:1$…`).

Comptes fictifs : Alice Martin (membre, client A = Clinique des Pins), Bruno Leroy (membre, client B = Transports Azur), Admin Plateforme (admin, rattaché à Clinique des Pins).

## Règles retenues

- **Connexion refusée** (e-mail inconnu, mauvais mot de passe, compte désactivé) : toujours le même message, « Invalid email or password. ». L'e-mail reste dans le champ, le mot de passe n'est jamais renvoyé.
- **Compte désactivé pendant une session** : `load_user()` renvoie `None` à la requête suivante. Le compte devient anonyme et doit se reconnecter.
- **Création d'un signalement** : le client vient **toujours du compte connecté**, admin compris. Un `client_id` ajouté au formulaire est ignoré. Un admin sans client ne peut pas créer de signalement (message explicite).
- **Modification** : `report.client` n'est jamais modifié.
- **Hors périmètre** : un signalement d'un autre client donne **404**, comme un signalement inexistant. Cela ne révèle même pas qu'il existe.
- **Suppression d'un client** encore rattaché à des comptes ou des signalements : **refusée** (message avec le nombre de comptes et de signalements). `ON DELETE RESTRICT` sert de seconde barrière.
- **Types** : tout compte connecté peut les consulter et les choisir ; seul l'admin peut les créer, modifier ou supprimer.
- **Garde-fous admin** : un admin ne peut ni se désactiver lui-même, ni s'enlever le rôle admin.
- **Visiteur anonyme** : redirigé vers `/login` pour une page HTML, **401 JSON** `{"error": "Authentication required."}` sur `/api/…`.

## Matrice d'accès (résultats obtenus)

Chaque profil a été testé dans une **session séparée**, sur une copie de la base. Le signalement 1 appartient au client A, le 2 au client B. Les POST ont été envoyés **avec un jeton CSRF valide** : on teste ainsi uniquement les droits.

| Action | Anonyme | Membre A | Membre B | Admin |
|---|---|---|---|---|
| `GET /reports` (liste) | 302 → login | 200 : 1, 3, 4 | 200 : 2, 5 | 200 : 1 à 5 |
| `GET /reports/1` (client A) | 302 → login | 200 | **404** | 200 |
| `GET /reports/2` (client B) | 302 → login | **404** | 200 | 200 |
| `GET /reports/1/edit` | 302 → login | 200 | **404** | 200 |
| `POST /reports/2/edit` | 302 → login | **404** | 303 | 303 |
| `POST /reports/1/delete` | 302 → login | 303 | **404** | 303 |
| `POST /reports/2/delete` | 302 → login | **404** | 303 | 303 |
| `POST /reports/new` | 302 → login | 303 (client A) | 303 (client B) | 303 (client de l'admin) |
| `GET /types` | 302 → login | 200 (lecture) | 200 (lecture) | 200 (+ actions) |
| `POST /types/new` | 302 → login | **403** | **403** | 303 |
| `GET /admin/clients` | 302 → login | **403** | **403** | 200 |
| `POST /admin/clients/new` | 302 → login | **403** | **403** | 303 |
| `GET /admin/users` | 302 → login | **403** | **403** | 200 |
| `POST /admin/users/1/toggle` | 302 → login | **403** | **403** | 303 |
| `GET /api/reports` | **401 JSON** | 200 : ses signalements | 200 : ses signalements | 200 : tous |
| `GET /logout` | 405 | 405 | 405 | 405 |

Tous les résultats correspondent à ce qui était attendu. Dans chaque refus (403, 404), on a vérifié que les données n'avaient pas changé.

## Autres vérifications

| Test | Résultat |
|---|---|
| POST sans jeton CSRF (connexion, déconnexion, modification) | 400, aucune écriture |
| Filtre `?type=2` (Ransomware) pour le membre A | aucun résultat (les signalements Ransomware sont au client B), message « No report matches this filter. » |
| Filtre `?type=2` pour l'admin | signalements 2 et 5 |
| Membre A envoie `client_id=2` en création ou en modification | signalement rattaché à / resté chez Clinique des Pins |
| Compte B désactivé par l'admin pendant que B est connecté | requête suivante de B : 302 → login ; API : 401 |
| Pages admin et JSON | aucune trace de `password_hash` ni d'empreinte `scrypt` ; l'API ne renvoie que `id` et `title` |

## Relevé réseau de la connexion (valeur du cookie masquée)

Relevé fait avec `curl` sur le serveur local. Dans le navigateur, l'onglet Réseau (F12) montre la même chose.

```
1) POST /login  (csrf_token, email, password)
   HTTP/1.1 303 SEE OTHER
   Location: /reports
   Vary: Cookie
   Set-Cookie: session=<masqué>; HttpOnly; Path=/; SameSite=Lax

2) GET /reports  (le navigateur suit la redirection)
   Cookie: session=<masqué>
   HTTP/1.1 200 OK

3) GET /api/reports  (même cookie)
   {"reports":[{"id":1,"title":"Suspicious emails..."},{"id":3,...},{"id":4,"title":"test"}]}

4) GET /api/reports  sans cookie
   HTTP/1.1 401 UNAUTHORIZED
   Content-Type: application/json
   {"error":"Authentication required."}
```

À observer dans l'onglet Réseau : la requête `login` (POST, statut 303), puis `reports` (GET, 200). Dans l'en-tête de requête de `reports`, on trouve `Cookie: session=…`. Pour le rapport, masquer cette valeur : quiconque la copie peut se faire passer pour le compte.

### Session Flask ≠ `db.session`

| | **Session Flask** (cookie `session`) | **`db.session`** (SQLAlchemy) |
|---|---|---|
| C'est quoi | Petites données liées à **un navigateur** : id du compte connecté, jeton CSRF | Une **transaction** avec la base de données |
| Où | Dans un cookie **signé** avec `SECRET_KEY` (lisible, mais impossible à modifier sans la clé) | Côté serveur, en mémoire, pendant une requête |
| Durée | Plusieurs requêtes, jusqu'à la déconnexion ou la fermeture du navigateur | Une requête (fermée à la fin) |
| Sert à | Savoir **qui** fait la requête | **Lire et écrire** des lignes (`add`, `commit`, `rollback`) |

## Configuration du cookie de session (`reports/config.py`)

| Réglage | Local (HTTP) | Déploiement HTTPS | Pourquoi |
|---|---|---|---|
| `SESSION_COOKIE_HTTPONLY` | `True` | `True` | le JavaScript de la page ne peut pas lire le cookie (limite le vol par XSS) |
| `SESSION_COOKIE_SAMESITE` | `"Lax"` | `"Lax"` | le cookie n'est pas envoyé avec un formulaire POST venant d'un autre site |
| `SESSION_COOKIE_SECURE` | `False` | `True` (via `SESSION_COOKIE_SECURE=1` dans l'environnement) | cookie envoyé uniquement en HTTPS. En local sur `http://127.0.0.1`, un cookie `Secure` ne reviendrait jamais et on ne pourrait pas se connecter |

Relevé avec `SESSION_COOKIE_SECURE=1` : `Set-Cookie: session=<masqué>; Secure; HttpOnly; Path=/; SameSite=Lax`.

`SECRET_KEY` reste dans `.env`, qui n'est pas versionné (`.gitignore`).
