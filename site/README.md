# Site vitrine StochastiQ

Site statique en anglais, sans dépendance ni police externe :

| Page | Contenu |
|---|---|
| `index.html` | accueil, conseiller en chat (`chat.js`), bandeau « Seen at » |
| `validation.html` | méthode et résultats de la validation du recommandeur, données dans `data/validation/` |
| `case-study.html` | étude de cas (log-normale à 6 qubits) avec les sorties réelles de l'API |
| `investors.html` | page investisseurs, imprimable en une page A4 (bouton « Download the one-pager ») |
| `blog.html` | retours des trois événements de Shanghai, avec dates et liens |
| `equipe.html` | équipe (tableau `TEAM` en bas de page : rôle, parcours, LinkedIn et photo facultatifs) et principes |
| `contact.html` | formulaire qui ouvre la messagerie du visiteur |
| `legal.html` | mentions légales et confidentialité (deux encadrés à compléter avant la mise en ligne) |

`style.css` est commun, `favicon.svg` et `og.png` (image de partage, 1200 × 630) aussi. **`config.js`** réunit les adresses : démo et API (ports locaux sur `localhost`, sous-domaines `demo.` et `api.` du domaine en production, ou valeurs fixées dans `PRODUCTION`) et adresse de contact (`CONTACT_EMAIL`, vide tant qu'elle n'est pas choisie : la page Contact l'indique et désactive le bouton). Les liens vers la démo portent l'attribut `data-demo`, que `config.js` réécrit.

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

Mise en ligne : [../deploy/DEPLOY.md](../deploy/DEPLOY.md).

## Le conseiller

- Il lit le message par règles (mots-clés) : forme de la distribution, nombre de variables (3 à 8), machines citées (IBM, IonQ, IQM, Rigetti), priorité qualité ou coût, tolérance en %. Ce n'est pas un modèle de langue.
- Il envoie à l'API les seuls paramètres extraits (jamais le texte du message), crée un problème temporaire, appelle le moteur V0 avec le compromis qualité / coût et la décision de tolérance, puis supprime ce problème.
- Sans API joignable, il donne une réponse générique (en production : « temporarily unavailable »).
- Les coûts machine viennent des fiches génériques : des ordres de grandeur, pas des devis.
