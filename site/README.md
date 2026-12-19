# Site vitrine StochastiQ

Site statique en anglais, sans dépendance ni police externe :

| Page | Contenu |
|---|---|
| `index.html` | accueil : le problème, le fonctionnement en 3 étapes, les 3 verdicts possibles, la preuve (validation), les cas d'usage, l'offre (conseil gratuit, étude payante) |
| `pricing.html` | redirection vers `license.html` (ancienne page des offres, gardée pour les liens existants) |
| `license.html` | la page des offres, en 2 cartes : gratuit (bibliothèque MIT + démo) ; **une seule licence** : 15 000 € d'activation une fois, puis 5 000 € par question métier et par an, 50 000 € par an au plus (illimité à partir de 10 questions), veille trimestrielle, journée de formation et support inclus. C'est un logiciel installé chez le client (installeur Windows ou image Docker), activé par un fichier de licence signé vérifié hors ligne ; section « How the license works », qui dit que c'est aujourd'hui un prototype (voir `docs/LICENCE_INSTALLATION.md`). La base de benchmarks n'est jamais vendue ni partagée. **Prix indicatifs, à garder identiques à `index.html`, `investors.html` et `zh.html`** |
| `zh.html` | résumé de l'accueil en chinois (démo et autres pages en anglais) |
| `use-cases.html` | cas d'usage avec leur statut : Available (le conseiller répond aujourd'hui) ou Partial ; la cryptographie post-quantique n'est citée qu'en une ligne de feuille de route |
| `docs.html` | documentation du produit : entrées, empreinte, voisins, classement, verdict, compromis, modèle de coût, glossaire, base, rapport, limites, FAQ |
| `demo.html` | démo à un seul cas d'usage (pricing Monte Carlo, log-normale 8 à 64 niveaux) : réponses réelles du moteur V0 figées dans `data/demo/monte-carlo.js`, donc sans serveur, y compris sur GitHub Pages ; étude d'exemple `files/stochastiq-sample-study-report.pdf` et `-summary.pdf` (copies de `studies/sample-lognormal-6/`, aux couleurs émeraude depuis le 19 décembre 2026 ; aperçus `images/study/*.webp`, rendus des pages 1 et 4 à 760 px de large : à refaire quand l'étude change) |
| `validation.html` | méthode et résultats de la validation du recommandeur, données dans `data/validation/` |
| `case-study.html` | étude de cas (log-normale à 6 qubits) avec les sorties réelles de l'API |
| `investors.html` | page investisseurs, imprimable en une page A4 (bouton « Download the one-pager ») |
| `blog.html` | retours des trois événements de Shanghai, avec dates, liens et photos (`images/blog/`, une par article, nommée comme son identifiant) |
| `equipe.html` | équipe (tableau `TEAM` en bas de page : rôle, parcours, LinkedIn et photo facultatifs) et principes |
| `contact.html` | formulaire de demande (étude, veille, benchmark de machine, investissement…) qui ouvre la messagerie du visiteur ; pré-rempli par `?offer=` (study, watch, pro, hardware, invest, research, other) et `&case=option-pricing` (boutons de la démo et de Pricing) |
| `legal.html` | mentions légales et confidentialité (deux encadrés à compléter avant la mise en ligne) |

Direction artistique (en tête de `style.css`, et `docs/brand/README.md` pour le logo) : noir légèrement vert et **émeraude du logo** (`#2cc89c`), angles vifs, sections en colonnes éditoriales (étiquette « 01 / … » collante à gauche), histogrammes comme relevés d'instrument, bandeau d'appel à l'action émeraude. Logo : `images/logo-mark.png` dans l'en-tête, `favicon.png` et `apple-touch-icon.png` pour les icônes (logo adopté le 19 décembre 2026, en remplacement des barres ambre). `chat.js` (conseiller en texte libre, qui a besoin de l'API) n'est plus inclus par aucune page. `style.css` est commun (chargé en `style.css?v=AAAAMMJJ, suivi d'une lettre si besoin` : changer ce numéro dans toutes les pages à chaque modification, sinon les navigateurs gardent l'ancienne version en cache), `favicon.png` et `og.png` (image de partage, 1200 × 630, régénérable avec `docs/brand/og-template.html`) aussi. **`config.js`** réunit les adresses : démo et API (ports locaux sur `localhost`, sous-domaines `demo.` et `api.` du domaine en production, ou valeurs fixées dans `PRODUCTION`) et adresse de contact (`CONTACT_EMAIL`, vide tant qu'elle n'est pas choisie : la page Contact l'indique et désactive le bouton). Les liens vers la démo portent l'attribut `data-demo`, que `config.js` réécrit.

Les données de `data/validation/` sont une copie de `../data/validation/` (à recopier si la validation est refaite) ; les chiffres des pages Validation et Case study sont ceux de la validation du 7 décembre 2026 et d'une exécution réelle de l'API.

## Lancer en local

```powershell
# 1. L'API, en autorisant l'origine du site (et celle de l'application web si besoin)
cd api
$env:CORS_ORIGIN = "http://localhost:5178,http://localhost:5176"
..\.venv\Scripts\uvicorn stochastiq_api.main:app --port 8000

# 2. Le site, dans un autre terminal, depuis la racine du dépôt
.venv\Scripts\python -m http.server 5176 --directory site
```

Ouvrir http://localhost:5176. « Try the demo » mène à l'application web, attendue sur http://localhost:5178 (`cd web; $env:VITE_API_URL="http://localhost:8000"; $env:VITE_SITE_URL="http://localhost:5176/"; npx vite --port 5178`) ; « Get in touch » mène à la page Contact. Dans l'application, « Back to site » ramène au site (`VITE_SITE_URL`). Le conseiller cherche l'API sur `http://localhost:8002` puis `http://localhost:8000` ; une autre adresse se passe en paramètre : `http://localhost:5176/?api=http://localhost:9000`.

Mise en ligne avec la démo et l'API (serveur, Caddy) : [../deploy/DEPLOY.md](../deploy/DEPLOY.md), avec `SITE_ONLY = false` dans `config.js`.

## Mise en ligne du site seul (GitHub Pages)

Le workflow [`../.github/workflows/pages.yml`](../.github/workflows/pages.yml) publie le dossier `site/` (et lui seul) sur GitHub Pages à chaque push sur `main` qui le modifie, ou à la demande depuis l'onglet Actions. Réglage à faire une fois : Settings › Pages › Source : « GitHub Actions ». Adresse : `https://<compte>.github.io/<dépôt>/`.

Mode « site seul » (`SITE_ONLY = true` dans `config.js`, et toujours sur une adresse en `.github.io`) : aucune démo ni API en ligne. Les liens marqués `data-demo` (et les blocs `data-demo-only` qui les entourent) sont masqués par la classe `no-demo`, et le conseiller donne la règle générale de la validation avec un renvoi vers la page Contact. En local (`localhost`), rien ne change.

Domaine personnalisé (par exemple `stochastiq.quantum.fr`) : le déclarer dans Settings › Pages › Custom domain, puis créer chez le gestionnaire du domaine un enregistrement `CNAME` vers `<compte>.github.io`. Il faut contrôler le domaine parent (`quantum.fr`) ou obtenir ce sous-domaine de son propriétaire.

## Le conseiller

- Il lit le message par règles (mots-clés) : forme de la distribution, nombre de variables (3 à 8), machines citées (IBM, IonQ, IQM, Rigetti), priorité qualité ou coût, tolérance en %. Ce n'est pas un modèle de langue.
- Il envoie à l'API les seuls paramètres extraits (jamais le texte du message), crée un problème temporaire, appelle le moteur V0 avec le compromis qualité / coût et la décision de tolérance, puis supprime ce problème.
- Sans API joignable, il donne une réponse générique (en production : « temporarily unavailable »).
- Les coûts machine viennent des fiches génériques : des ordres de grandeur, pas des devis.

## Régénérer les données de la démo

Les réponses de `demo.html` viennent de l'API locale (moteur V0, 4 profils de machines, tolérance 10 %, priorité 0 et 1) : pour chaque taille de 3 à 6 qubits, un problème log-normal temporaire est créé, recommandé puis supprimé. Après un changement de la base ou du moteur, relancer l'API puis `python scripts/build_site_demo.py --api http://localhost:8000`, qui réécrit `data/demo/monte-carlo.js` (la date de calcul s'affiche en bas de la démo).

## Publication

Le workflow `.github/workflows/pages.yml` publie le site à chaque push sur `main` qui modifie `site/`. Un push qui ne touche pas `site/` ne republie rien. Si un déploiement échoue sans changement à faire (erreur passagère de GitHub), le relancer depuis l'onglet Actions (« Re-run jobs » ou « Run workflow »).
