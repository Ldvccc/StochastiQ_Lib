# Mise en ligne de StochastiQ (site, démo, API)

Ce dossier met en ligne le site vitrine, l'application de démonstration et l'API sur un seul serveur, en HTTPS :

| Adresse | Contenu | Service |
|---|---|---|
| `https://DOMAIN` | site vitrine (`site/`) | Caddy, fichiers statiques |
| `https://www.DOMAIN` | redirection vers `https://DOMAIN` | Caddy |
| `https://demo.DOMAIN` | application web | conteneur `web` (nginx) |
| `https://api.DOMAIN` | API, appelée par la démo et par le conseiller du site | conteneur `api` |

Caddy (image officielle `caddy:2-alpine`) obtient et renouvelle seul les certificats Let's Encrypt. C'est la seule image ajoutée par rapport au `docker-compose.yml` de développement.

## Prérequis

- Un serveur Linux avec Docker et Docker Compose (2 vCPU et 4 Go de RAM suffisent pour une démo ; le premier démarrage entraîne le modèle de prédiction pendant quelques minutes).
- Un nom de domaine, avec des enregistrements DNS A (et AAAA si IPv6) pour `DOMAIN`, `www.DOMAIN`, `demo.DOMAIN` et `api.DOMAIN` vers l'adresse du serveur.
- Les ports 80 et 443 ouverts (80 sert à la validation des certificats).

## Mise en ligne

```bash
git clone <dépôt> stochastiq && cd stochastiq
cp deploy/.env.prod.example deploy/.env
# Remplir DOMAIN (ex. stochastiq.com) et SECRET_KEY :
python3 -c "import secrets; print(secrets.token_urlsafe(48))"
docker compose -f deploy/docker-compose.prod.yml --env-file deploy/.env up -d --build
```

Attendre que l'API soit « healthy » (`docker compose -f deploy/docker-compose.prod.yml ps`), puis remplir la démo :

```bash
docker compose -f deploy/docker-compose.prod.yml --env-file deploy/.env exec api python ../scripts/seed_demo.py
```

Le script crée l'exemple de la visite guidée (« Case study: asset returns, log-normal (6 variables) », son entraînement et sa recommandation), deux autres problèmes et quelques runs. Il ne fait rien si l'espace contient déjà des problèmes.

## Avant d'annoncer l'adresse

1. **Adresse de contact** : renseigner `CONTACT_EMAIL` en tête de `site/config.js`. Tant qu'elle est vide, la page Contact affiche « being set up » et désactive le bouton.
2. **Mentions légales** : compléter les deux encadrés « To be completed » de `site/legal.html` (éditeur, adresse, directeur de la publication, hébergeur). Les mentions sont obligatoires pour un site édité en France.
3. **Image de partage** : les réseaux sociaux attendent une adresse absolue pour `og:image`. Depuis la racine du dépôt :
   ```bash
   sed -i 's|content="og.png"|content="https://DOMAIN/og.png"|' site/*.html
   ```
4. Vérifier `https://DOMAIN/index.html` : le voyant du conseiller doit indiquer « engine connected ».

Les adresses de la démo et de l'API sont déduites du domaine par `site/config.js` (`demo.` et `api.` devant le domaine du site). Pour d'autres adresses, remplir `PRODUCTION` dans ce fichier.

## La démo publique : ce qu'il faut savoir

- L'API tourne en mode local (`LOCAL_MODE=true`), sans compte : tous les visiteurs partagent le même espace et peuvent voir, créer ou supprimer ce qui s'y trouve. Hors `ENV=dev`, l'API refuse ce mode sauf avec `PUBLIC_DEMO=true`, posé ici volontairement ; le `SECRET_KEY` fort reste exigé.
- Le conseiller du site supprime le problème temporaire qu'il crée dès qu'il a répondu ; les visiteurs de l'application, eux, peuvent laisser des traces.
- Les calculs lancés comme runs sont limités par l'API : 10 minutes au plus par run, 2 runs en cours au plus par utilisateur, donc pour tout l'espace partagé. Les recommandations instantanées (`/recommend`, utilisées par le conseiller) ne passent pas par cette file, et il n'y a pas de limitation de débit par adresse IP : à ajouter (par exemple dans Caddy) si la démo est très exposée.
- Pour une démonstration à un client avec ses propres données, préférer une instance séparée en mode équipe (`LOCAL_MODE=false`, `PUBLIC_DEMO=false`), avec comptes.

### Remise à zéro de la démo

```bash
docker compose -f deploy/docker-compose.prod.yml --env-file deploy/.env stop api
docker compose -f deploy/docker-compose.prod.yml --env-file deploy/.env run --rm --no-deps api sh -c "rm -f /data/stochastiq.db"
docker compose -f deploy/docker-compose.prod.yml --env-file deploy/.env up -d api
docker compose -f deploy/docker-compose.prod.yml --env-file deploy/.env exec api python ../scripts/seed_demo.py
```

Le modèle de prédiction (`/data/models`) est conservé. Ces quatre lignes peuvent passer dans une tâche cron hebdomadaire, avant un rendez-vous par exemple.

## Mise à jour

```bash
git pull
docker compose -f deploy/docker-compose.prod.yml --env-file deploy/.env up -d --build
```

Le site (`site/`) est monté en lecture seule dans Caddy : une modification des pages est en ligne dès le `git pull`, sans reconstruction.

## Sauvegarde

La base de la démo et le modèle sont dans le volume `api-data`, les certificats dans `caddy-data`. Une démo se reconstruit avec `seed_demo.py` : la sauvegarde n'est utile que pour garder des données saisies à la main.
