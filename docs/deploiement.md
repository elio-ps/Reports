# Déploiement envisagé de Cyber Reports

> Architecture **prévue** (TP3 §6). Rien n'est installé ni déployé publiquement.

## Schéma

```
  Réseau d'un client (ex. une entreprise)          Internet          Serveur de la plateforme
 ┌──────────────────────────────────────┐                      ┌──────────────────────────────────────────────┐
 │                                      │                      │                                              │
 │  ┌────────────┐      ┌────────────┐  │   HTTPS (TLS 1.2+)   │  ┌───────────────┐   HTTP    ┌────────────┐  │
 │  │ Navigateur │─(1)─▶│   Proxy    │──┼──────── (2) ────────▶│  │ Reverse proxy │───(3)────▶│   Flask    │  │
 │  │  employé   │      │   direct   │  │    tunnel CONNECT    │  │    (nginx)    │ 127.0.0.1 │ (Gunicorn) │  │
 │  └────────────┘      └────────────┘  │                      │  │  ★ TLS ici    │   :8000   └─────┬──────┘  │
 │                                      │                      │  └───────────────┘                 │ (4)     │
 │      agit pour les employés          │                      │   agit pour le serveur      fichier local    │
 └──────────────────────────────────────┘                      │                             ┌──────▼──────┐  │
                                                               │                             │ reports.db  │  │
                                                               │                             │  (SQLite)   │  │
                                                               │                             └─────────────┘  │
                                                               └──────────────────────────────────────────────┘
  ★ = terminaison TLS : le chiffrement HTTPS commence au navigateur et s'arrête au reverse proxy.
```

## Rôle de chaque composant

| Composant | Rôle |
|---|---|
| **Navigateur** | Affiche les pages, envoie les formulaires et le cookie de session. Il ne connaît que l'adresse publique `https://…` du reverse proxy. |
| **Proxy direct d'établissement** | Installé dans le réseau d'un client de la plateforme. Il agit **pour les employés** (côté client) : toutes leurs connexions vers Internet passent par lui. Il filtre les sites autorisés, journalise les accès et peut mettre en cache. Pour HTTPS, il ouvre un tunnel (`CONNECT`) et ne voit que le nom du site, pas le contenu chiffré. |
| **Reverse proxy (nginx)** | Seule porte d'entrée publique. Il agit **pour le serveur** : il reçoit les requêtes à la place de Flask. Il **termine TLS** (il détient le certificat), redirige HTTP vers HTTPS, ajoute les en-têtes de sécurité (HSTS…), limite la taille des requêtes et transmet la requête à Flask. |
| **Application Flask** (via Gunicorn) | Exécute le code : routes, validation, sessions, droits d'accès. Elle n'est **pas** exposée sur Internet. |
| **Fichier SQLite** `instance/reports.db` | Stocke les données. Ce n'est pas un serveur : Flask ouvre directement le fichier. |

**Différence entre les deux proxies :** le proxy direct représente les **clients** (il est choisi par l'entreprise qui navigue). Le reverse proxy représente le **serveur** (il est choisi par l'hébergeur de l'application). Le navigateur sait qu'il passe par le proxy direct, mais il ne sait pas qu'il y a un Flask derrière le reverse proxy.

## Protection de chaque connexion

| # | Connexion | Protocole | Mesures de protection |
|---|---|---|---|
| 1 | Navigateur → proxy direct | HTTP `CONNECT` sur le réseau interne du client | Réseau de l'entreprise. Le contenu reste chiffré de bout en bout jusqu'au reverse proxy (le tunnel ne déchiffre pas). |
| 2 | Navigateur → reverse proxy | **HTTPS (TLS 1.2 ou 1.3)**, port 443, sur Internet | Réseau **non fiable** : TLS obligatoire. Certificat valide, redirection HTTP → HTTPS, HSTS, cookie de session `Secure` + `HttpOnly` + `SameSite`. |
| 3 | Reverse proxy → Flask | **HTTP simple** sur `127.0.0.1:8000` (ou socket Unix) | La connexion ne quitte pas la machine : pas besoin de TLS. Gunicorn n'écoute **que** sur `127.0.0.1` et le pare-feu bloque le port 8000 depuis l'extérieur : seul le reverse proxy peut joindre Flask. Flask ne fait confiance aux en-têtes `X-Forwarded-For` / `X-Forwarded-Proto` que s'ils viennent de ce proxy (`ProxyFix` avec 1 proxy). *Si Flask était sur une autre machine :* réseau privé et TLS aussi sur ce tronçon. |
| 4 | Flask → SQLite | Lecture/écriture d'un fichier local, **aucun réseau** | Fichier hors des dossiers servis par nginx. Droits Unix limités à l'utilisateur du service Flask. Sauvegardes régulières. |

## En résumé

- **TLS est terminé au reverse proxy.** Entre le navigateur et lui, tout est chiffré. Entre lui et Flask, c'est du HTTP local, protégé parce qu'il ne sort pas de la machine.
- La connexion du navigateur passe par Internet et doit être chiffrée. La connexion proxy → Flask est interne et protégée par l'isolement réseau.
- Le **proxy direct** agit pour les utilisateurs d'un client. Le **reverse proxy** agit pour notre serveur.
