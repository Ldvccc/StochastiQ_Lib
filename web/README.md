# Application web StochastiQ

Front React (Vite, TypeScript, React Router, Recharts) de StochastiQ, version 0.4.0. Il ne fait qu'appeler l'API (`api/`). L'interface est en anglais ; les nombres sont affichés avec le point décimal.

## Organisation de l'interface (0.4.0)

- **Cadre** (`src/components/Layout.tsx`) : barre du haut (logo, fil d'Ariane, recherche, documentation, compte en mode équipe), navigation à gauche, barre d'état en bas (moteur joignable, nombre de résultats de la base, version, « Offline » dans l'application de bureau).
- **Navigation en mode local** : *Workspace* (Home, Licence), *Workflow* (Problem, Analysis, Reports, numérotés), *Tools* (outils avancés repliés : Training, My ansätze, Ansatz ranking, Diagnostic, Hardware comparison, Comparator, Ansatz catalogue, Barren plateau ; Run history), puis Documentation.
- **Analysis** (`src/pages/AnalysisPage.tsx`, `src/pages/AdvisorPanel.tsx`, `src/pages/StudyPanel.tsx`) : 1. verdict prédit par la base de benchmarks (`POST /recommend`, instantané, marqué « Predicted verdict ») ; 2. « Verify and write the report » : entraînement de la configuration conseillée, verdict mesuré et documents (`POST /study`). Une question non activée renvoie vers sa fiche. L'ancien écran Recommendation (classement de 2 à 7 ansatz par runs) devient l'outil avancé *Ansatz ranking* (route `recommandation`).
- **Reports** (`src/pages/ReportsPage.tsx`) : l'archive des études Go / No-Go, une carte par problème, études de la plus récente à la plus ancienne avec trimestre, verdict et mention « changed ». Les documents se rouvrent par `src/lib/documents.ts`, commun avec l'encart d'étude (`StudyPanel.tsx`) : nouvel onglet dans le navigateur, navigateur du poste dans l'application de bureau.
- **Licence** (`src/pages/LicencePage.tsx`, `src/components/LicenceContext.tsx`) : état lu une fois par le cadre et partagé ; bandeau en tête des écrans quand les calculs sont désactivés ; titulaire, questions et édition dans la barre d'état. Activation des questions et pré-diagnostic (`src/components/QuestionActivation.tsx`) dans la fiche d'un problème ; avis de doublon à l'import. Écran *Problems* : onglets CSV file, Formula (modèles de départ, paramètres nommés) et Reference shape ; seuls les exemples livrés portent la pastille *Example*. Le déroulé d'une étude (`src/lib/study.ts`) sert à l'encart d'étude et à la réétude trimestrielle de *Reports*.
- **Recherche rapide** `Ctrl+K` (`src/components/CommandPalette.tsx`) : écrans et articles, sans tenir compte des accents.
- **Documentation intégrée** (`src/lib/docs.tsx`, `src/pages/DocsPage.tsx`) : 16 articles en 4 groupes. À tenir à jour quand un écran change.
- **Icônes** : `src/components/icons.tsx`, tracés SVG maison, sans dépendance.

## Lancement (PowerShell)

L'API doit tourner sur http://localhost:8000 (voir `api/README.md`).

```powershell
cd web
npm install
Copy-Item .env.example .env   # VITE_API_URL (API, port 8000 par défaut), VITE_SITE_URL (site vitrine, port 5176 par défaut)
npm run dev                   # http://localhost:5173
```

Autres commandes : `npm test` (Vitest et React Testing Library), `npm run build` (vérification des types, puis build dans `dist/`).

## Session

Le jeton JWT est gardé en mémoire et dans `sessionStorage`. C'est un compromis :
- la session survit au rechargement de l'onglet et disparaît à sa fermeture ;
- en revanche, un script injecté (XSS) pourrait lire le jeton.

Un cookie `HttpOnly` serait plus sûr, mais il demanderait une protection CSRF, hors périmètre de ce prototype. Toute réponse 401 de l'API efface la session et renvoie vers la page de connexion.

## Rôles dans l'interface

La matrice des droits vient de l'API (`GET /roles`). Une action interdite par le rôle reste visible : elle est désactivée, avec la raison en infobulle et pour les lecteurs d'écran.

## Charte

Charte émeraude du site (voir `docs/brand/README.md`) : couleurs, polices, rayons, ombres et anneau de focus en variables CSS dans `src/styles/theme.css`, sans framework CSS. Les noms de variables `--violet*` sont historiques : elles contiennent l'émeraude (`#2cc89c`). Graphiques (`src/components/charts.tsx`) : série principale `#1fae86`, puis `#338ced`, `#e24d8b`, `#9887ef`, palette vérifiée pour le contraste et les daltonismes sur le fond sombre. Les contrastes texte/fond respectent 4,5:1. Le verdict « GO » est la seule pastille verte ; les autres restent neutres.
