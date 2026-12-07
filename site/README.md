# Site vitrine StochastiQ

Site statique : `index.html` (accueil et conseiller en chat), `blog.html` (retours d'événements à Shanghai) ; tout le site est en anglais, `equipe.html`, `style.css`, `chat.js`. Aucune dépendance.

## Lancer en local

```powershell
# 1. L'API, en autorisant l'origine du site (et celle de l'application web si besoin)
cd api
$env:CORS_ORIGIN = "http://localhost:5173,http://localhost:5176"
..\.venv\Scripts\uvicorn stochastiq_api.main:app --port 8000

# 2. Le site, dans un autre terminal, depuis la racine du dépôt
.venv\Scripts\python -m http.server 5176 --directory site
```

Ouvrir http://localhost:5176. Le bouton « Get in touch » mène à la démo du produit, l'application web, attendue sur http://localhost:5178 (`cd web; $env:VITE_API_URL="http://localhost:8000"; $env:VITE_SITE_URL="http://localhost:5176/"; npx vite --port 5178`) ; changer l'adresse dans les liens `localhost:5178` des trois pages si elle tourne ailleurs. Dans l'application, le bouton « Back to site » ramène au site (adresse donnée par `VITE_SITE_URL`). Le conseiller cherche l'API sur `http://localhost:8002` puis `http://localhost:8000` ; une autre adresse se passe en paramètre : `http://localhost:5176/?api=http://localhost:9000`.

## Le conseiller

- Il lit le message par règles (mots-clés) : forme de la distribution, nombre de variables (3 à 8), machines citées (IBM, IonQ, IQM, Rigetti), priorité qualité ou coût, tolérance en %. Ce n'est pas un modèle de langue.
- Il crée un problème « Conseiller : … » dans l'espace local, puis appelle le moteur V0 avec le compromis qualité / coût et la décision de tolérance.
- Sans API joignable, il donne une réponse générique et propose de lancer le moteur local.
- Les coûts machine viennent des fiches génériques : des ordres de grandeur, pas des devis.
