# TP3 : notes et relevés

## Commandes (depuis la racine du projet, venv activé)

Le code est rangé dans le paquet `reports/`. Le fichier `app.py` à la racine sert seulement de point d'entrée : il appelle `create_app()`. On lance donc toujours l'application comme avant :

```bash
python -m flask --app app run --debug        # lancer le site
python -m flask --app app shell              # shell Flask
python -m flask --app app db migrate -m "…"  # générer une migration (puis la LIRE)
python -m flask --app app db upgrade         # appliquer
python -m flask --app app db current         # version de la base
python -m flask --app app routes             # liste des routes et méthodes
```

## Organisation des fichiers

```
app.py              point d'entrée : app = create_app()
reports/
├── __init__.py     create_app() : config, init_app() des extensions, routes
├── config.py       configuration (SECRET_KEY lue dans l'environnement)
├── extensions.py   db, migrate, csrf + PRAGMA foreign_keys=ON pour SQLite
├── models.py       Report, ReportType
├── validation.py   règles de validation des formulaires
├── views.py        vues + register_routes(app)
├── data.py         coordonnées de la carte
├── templates/      form.html sert à la création ET à la modification
└── static/
migrations/          historique conservé (3dfa829ebe88 → 21d5863fd49c)
instance/reports.db  même base qu'avant la réorganisation
```

Les routes sont enregistrées avec `app.add_url_rule()` et non dans un Blueprint. Ainsi les noms utilisés par `url_for()` (`reports`, `report`, `new_report`…) n'ont pas changé.

## §3 : échec d'intégrité dans le shell Flask (relevé)

```
>>> before = db.session.scalar(select(func.count()).select_from(Report))
Reports before: 4
>>> bad = Report(title="X" * 81, description="Title too long on purpose.")
>>> db.session.add(bad)
>>> try:
...     db.session.commit()
... except IntegrityError as error:
...     print("Refused by the database:", error.orig)
...     db.session.rollback()
Refused by the database: CHECK constraint failed: ck_report_title_length
Reports after rollback: 4
Long title saved? False
>>> good = Report(title="Ransomware note on a laptop", description="A ransom message appeared on an accountant's laptop.")
>>> db.session.add(good); db.session.commit()
Valid write after rollback, new id: 5
```

Après `rollback()`, la session est de nouveau utilisable : l'écriture valide suivante réussit.

## §4 : types de problèmes

- Sauvegarde avant migration : `instance/backups/reports-before-types.db` (5 signalements).
- Migration `21d5863fd49c` : table `report_type` et colonne `report.type_id` **nullable** (« sans type » autorisé). Alembic recrée la table `report` (mode batch) : les 5 signalements et les contraintes CHECK ont été vérifiés après coup.
- **Règle de suppression d'un type utilisé : refus.** Le message indique combien de signalements l'utilisent. Il faut d'abord les passer à un autre type ou à « No type ». Il y a deux barrières :
  1. `delete_type()` vérifie `type.reports` et affiche un message d'erreur ;
  2. la clé étrangère `ON DELETE RESTRICT` (avec `PRAGMA foreign_keys=ON`) fait refuser la suppression par la base elle-même. `passive_deletes="all"` empêche SQLAlchemy de remettre `type_id` à NULL à sa place.
- Un `type_id` reçu du formulaire est accepté seulement s'il est vide (« No type ») ou s'il correspond à un type existant en base. Sinon : erreur 400 et aucune écriture.
- Filtre : `/reports?type=<id>`, `/reports?type=none` (sans type) ou `/reports` (tout). Le filtrage se fait avec `select(Report).where(...)`.
