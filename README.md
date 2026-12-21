# StochastiQ

StochastiQ est un prototype de diagnostic d'ansatz Qiskit pour les machines de Born quantiques (QCBM). Il mesure l'expressibilité, l'intrication et la variance du gradient d'un circuit paramétré, ainsi que son coût de transpilation sur quelques topologies matérielles. Une API et une application web permettent à une petite équipe de lancer ces diagnostics, de les commenter et de suivre l'activité d'un projet.

Depuis la version 0.3, un client apporte sa distribution de probabilités (le « problème ») et ses propres ansatz, les entraîne en simulation, avec ou sans bruit, et les compare à des méthodes classiques simples. Une IA, entraînée sur une base de résultats qui s'enrichit à chaque run, prédit la qualité atteignable et recommande un ansatz, ou dit quand le quantique ne se justifie pas.

**Mode local par défaut (v0.4)** : l'application s'ouvre directement sur un espace de travail unique, sans compte ni équipe, avec un parcours en 3 étapes (Problème, Analyse, Rapports) et des outils avancés repliés (entraînement, ansatz personnalisés, classement des ansatz, diagnostics). `LOCAL_MODE=false` rétablit les comptes, les projets, les rôles et les invitations (mode équipe) ; le mode local n'est permis qu'avec `ENV=dev`.

**Prototype universitaire, pas une application de production** : il n'y a pas d'audit de sécurité, pas de réinitialisation de mot de passe, pas d'envoi d'e-mails, une base SQLite et pas de file de jobs externe. Voir « Limites du prototype ».

## Où en est le projet (mise à jour du 19 décembre 2026)

Le détail, version par version, est dans [`CHANGELOG.md`](CHANGELOG.md). Cette section dit en une page ce qui existe et ce qui manque.

**Ce qui fonctionne**

| Domaine | État |
|---|---|
| Bibliothèque `src/stochastiq/` (0.2.0) | Diagnostics d'ansatz, entraînement QCBM exact ou bruité, références classiques (autorégressif, réseau de tenseurs, RBM, histogramme), partage entraînement / test des échantillons |
| Application 0.4.0 (`api/` + `web/`) | Mode local par défaut (sans compte), parcours en 3 étapes (Problem, Analysis, Reports), outils avancés repliés ; mode équipe conservé (`LOCAL_MODE=false`). Interface de logiciel : barre du haut, recherche `Ctrl+K`, documentation intégrée (16 articles), barre d'état, charte émeraude |
| Étude Go / No-Go | Synthèse d'une page et rapport complet (PDF), modèle livré, `study.json`. Par script (`scripts/build_study.py`) ou dans l'application. Chaque étude est gardée dans l'écran *Reports*, rangée par question métier, avec le trimestre, l'édition du moteur, le verdict et sa variation ; les anciens rapports se rouvrent tels qu'ils ont été remis |
| Licence et veille trimestrielle | Licence signée (Ed25519) vérifiée hors ligne, écran *Licence*. Une **question métier** (un jeu de données, toutes tailles) (fichier CSV, formule mathématique ou forme de référence) s'**active** d'un clic et compte alors pour l'année ; seuls les exemples livrés avec l'application sont hors licence ; avant, import et **pré-diagnostic** gratuits et illimités, après, recommandation, entraînements et études illimités sur ces données ; sans licence valide, lecture seule. **Édition trimestrielle** du moteur (`data/edition.json`) notée dans chaque étude ; *Reports* signale les questions à réétudier avec la nouvelle édition et les refait d'un clic ([`docs/LICENCE_INSTALLATION.md`](docs/LICENCE_INSTALLATION.md)) |
| Base du moteur | 9 184 résultats, 2 296 entraînements, 82 problèmes de 2 à 8 qubits (dont les 55 problèmes métier de la campagne 2027-01) ; modèle de prédiction V1 réentraîné (voir [`docs/PREDICTION.md`](docs/PREDICTION.md)) |
| Résultat scientifique | Le QCBM bat les modèles classiques sur Ising à 8 qubits, à budget de paramètres serré ; à 9 et 10 qubits l'avantage tient au même budget et disparaît avec 50 % de paramètres en plus. C'est un avantage de budget, pas un avantage général ([`docs/CAMPAGNE_2027-01.md`](docs/CAMPAGNE_2027-01.md)) |
| Application de bureau Windows | Installeur `StochastiQ-Setup-0.4.0.exe`, hors ligne, sans droits administrateur ; sa fabrication est gardée hors du dépôt public |
| Site | `site/`, publié sur GitHub Pages ; étude d'exemple téléchargeable ([`site/README.md`](site/README.md)) |
| Charte | Logo et couleurs uniques pour le site, l'application, l'installeur, les rapports d'étude et les documents clients ([`docs/brand/README.md`](docs/brand/README.md)) |

**Ce qui n'existe pas encore**

- Le paquet de mise à jour trimestrielle signé : une nouvelle édition arrive aujourd'hui par un nouvel installeur. L'installeur n'est pas signé (avertissement SmartScreen). La clé d'essai n'est pas en libre téléchargement : on l'émet à la main.
- Aucun calcul sur une vraie machine depuis l'application : les machines sont simulées d'après des fiches génériques. `scripts/run_on_ibm_qpu.py` reste un script séparé.
- La réétude trimestrielle se lance d'un clic dans *Reports*, mais pas toute seule.
- Les deux présentations PowerPoint (pitch investisseurs, présentation produit) gardent l'ancienne palette violette.
- Problèmes au-delà de 10 qubits : pas testés.

## Contenu du dépôt

| Partie | Dossier | Description |
|---|---|---|
| Bibliothèque | `src/stochastiq/` | calculs (Qiskit), sans aucune dépendance web ; version 0.2.0 |
| API | `api/` | FastAPI, SQLAlchemy, SQLite, Alembic ; base de résultats et IA de prédiction dans `api/stochastiq_api/ml/` ; voir [`api/README.md`](api/README.md) |
| Application web | `web/` | React, Vite, TypeScript ; voir [`web/README.md`](web/README.md) |
| Site | `site/` | site vitrine statique ; voir [`site/README.md`](site/README.md) |
| Études | `studies/` | études Go / No-Go d'exemple (HTML, PDF, `study.json`) |
| Article | `paper/` | article scientifique et ses figures ; voir [`paper/README.md`](paper/README.md) |
| Dashboard Streamlit | `dashboard/` | **outil local, hors application web** ; voir [`dashboard/README.md`](dashboard/README.md) |
| Scripts | `scripts/` | `seed_demo.py` (comptes, projet et runs fictifs), `build_results.py` (grille de référence), `train_predictor.py` (IA), `build_study.py` (rapport d'étude Go / No-Go) |
| Données | `data/results_grid.csv` | export de la grille de référence, qui sert à entraîner l'IA |
| Documentation | `docs/` | [architecture](docs/ARCHITECTURE.md), [rôles](docs/ROLES.md), [API](docs/API.md), [métriques](docs/METRIQUES.md), [prédiction](docs/PREDICTION.md), [base de benchmarks](docs/BENCHMARKS.md), [robustesse et matériels](docs/ROBUSTESSE.md), [recommandation et compromis](docs/RECOMMANDATION.md), [validation du recommandeur](docs/VALIDATION.md) |

## Lancement en local (PowerShell)

Prérequis : Python 3.10 ou plus récent, Node.js 20 ou plus récent. Depuis la racine du dépôt :

```powershell
# 1. Environnement Python : bibliothèque et API
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -e ".[dev,dashboard,examples,noise,qasm3]"
pip install -e ".\api[dev]"
Copy-Item .env.example api\.env          # adapter SECRET_KEY hors développement

# 2. API (http://localhost:8000, documentation sur /docs)
cd api
uvicorn stochastiq_api.main:app --reload --port 8000
```

Dans un second terminal :

```powershell
# 3. Application web (http://localhost:5173)
cd web
npm install
npm run dev
```

Modèle de prédiction : sans modèle, `/predict` et la recommandation répondent 409 « Aucun modèle entraîné ». Pour l'entraîner (environ 2 minutes) dans `api\models`, le dossier lu par l'API lancée depuis `api\` :

```powershell
python scripts\train_predictor.py --csv data\results_grid.csv --models-dir api\models
```

Données de démonstration (facultatif, depuis la racine, avec le venv actif). Le script entraîne aussi le modèle s'il est absent de `MODELS_DIR` :

```powershell
$env:MODELS_DIR = "api\models"
python scripts\seed_demo.py --database-url sqlite:///./api/stochastiq.db
```

## Lancement avec Docker

```powershell
Copy-Item .env.example .env              # ENV=prod impose un SECRET_KEY d'au moins 32 caractères
docker compose up --build
```

L'application web est servie sur http://localhost:5173 et l'API sur http://localhost:8000. La base SQLite et le modèle de prédiction (`/data/models`) sont conservés dans le volume `api-data`. **Au premier démarrage, le conteneur de l'API entraîne le modèle de prédiction** à partir de `data/results_grid.csv` : comptez **environ 2 minutes** (103 et 106 s mesurées) **avant que l'API réponde** ; le front attend que l'API soit prête. `/predict` fonctionne donc dès une installation neuve. Les démarrages suivants réutilisent le modèle du volume. Pour charger les données de démonstration dans le conteneur :

```powershell
docker compose exec api python /app/scripts/seed_demo.py
```

Mise en ligne sur un domaine, en HTTPS (site, démo et API) : voir [deploy/DEPLOY.md](deploy/DEPLOY.md).

## Étude « Go / No-Go quantique » (livrable exportable)

`scripts/build_study.py` produit le livrable de la piste A ([docs/PISTES.md](docs/PISTES.md)) : un rapport d'étude en anglais pour un décideur non spécialiste (verdict chiffré, comparaison au meilleur modèle classique de même taille, coût sur machines, conditions d'un « go », méthode et limites), le meilleur modèle classique livré et les sorties brutes du moteur. Le script lance l'API en mémoire sur une base temporaire (la base de l'application n'est pas touchée) et n'a besoin ni du modèle de prédiction ni d'un serveur ; le PDF est imprimé par Chrome ou Edge sans interface, s'il en trouve un.

```powershell
python scripts\build_study.py --out studies\sample-lognormal-6          # étude d'exemple, environ 1 minute
python scripts\build_study.py --csv probas.csv --title "Claim sizes" --client "ACME" --out studies\acme
python scripts\build_study.py --from-json studies\sample-lognormal-6\study.json   # refait seulement les rapports
python scripts\build_study.py --samples examples\data\two_assets_daily_returns.csv --ranges="-6:6;-3:3" --qubits 6 --holdout 0.3 --example-data --out studies\example-two-assets-6
```

Sorties : `summary.pdf` (synthèse d'une page : verdict, erreur de chaque modèle à taille égale, chiffres clés, que faire, contrôle sous cinq mesures d'erreur), `report.pdf` (rapport complet de 8 pages A4 : couverture, synthèse, données, quantique contre classique, matériel, perspectives, modèle livré, méthode), leurs versions HTML, `model.json` (table des probabilités et, pour une RBM, ses poids), `study.json`. L'étude d'exemple, sur la log-normale à 6 qubits de l'étude de cas du site, est dans [studies/sample-lognormal-6/](studies/sample-lognormal-6/).

**Échantillons bruts** (`--samples`, ou le format « Raw samples » de l'import CSV dans l'application) : une ligne par observation, une colonne par variable, un intervalle `min:max` par variable.
- **Partie de test** : une part des échantillons (`--holdout`, 30 % par défaut, tirage reproductible) est mise de côté avant tout apprentissage. Les modèles, quantique et classiques, n'apprennent que sur le reste ; l'étude les compare sur cette partie de test, et le verdict suit cette comparaison, avec la même tolérance.
- **Plusieurs partages** (`--splits`, 5 par défaut ; 5 aussi dans l'application) : le partage est refait au hasard, et chaque modèle est réentraîné sur chaque partage. Les erreurs affichées et le verdict sont des moyennes, et le rapport donne le tableau partage par partage. Un seul partage ne suffit pas : d'un tirage à l'autre, l'erreur d'un même modèle varie de 1 à 2 points, plus que l'écart entre les meilleurs modèles. Les partages suivants sont tirés des comptes par case (`resplit_binned`), ce qui équivaut à repartager les échantillons bruts pour des modèles qui ne voient que les cases.
- **Concurrents** : l'histogramme des échantillons d'entraînement (l'ancienne « table exacte ») devient un concurrent comme les autres.
- **Ce que montre le rapport** :
  - l'erreur d'entraînement et l'erreur de test de chaque modèle ;
  - le plancher du bruit d'échantillonnage, c'est-à-dire l'erreur qu'aurait un modèle parfait sur autant d'échantillons de test ;
  - le nombre de partages où le même camp reste devant (avec un seul partage : la part des rééchantillonnages de la partie de test).
- **Exemple** : [studies/example-two-assets-6/](studies/example-two-assets-6/), sur des données **générées** (`scripts/make_example_samples.py` : 1 000 jours de rendements de deux facteurs de risque corrélés, `examples/data/two_assets_daily_returns.csv`). En moyenne sur 5 partages, le QCBM fait 10,7 % d'erreur de test contre 9,6 % pour le meilleur modèle classique (autorégressif), pour un bruit d'échantillonnage de 8,4 % sur 300 jours de test. Le classique est devant dans 4 partages sur 5 ; le verdict est « NOT YET ».
- **Taille d'échantillon** : [studies/sample-size/](studies/sample-size/) refait l'étude sur 1 000, 3 000 et 10 000 jours (`examples/data/two_assets_daily_returns_10000.csv`, sous-ensembles emboîtés), et `scripts/explore_sample_size.py` compare les modèles à 6 et 8 qubits avec, en plus, un histogramme lissé et une KDE (résultats dans `data/exploration/sample-size/`).

**Sur une vraie machine IBM** : `scripts/run_on_ibm_qpu.py` (clé API à coller en tête du fichier, `pip install qiskit-ibm-runtime`) demande au moteur la configuration conseillée pour une machine IBM et l'erreur qu'il prédit, l'entraîne en simulation, l'exécute sur la machine la moins chargée et compare la mesure à la prédiction ; `--fake` fait une répétition sans clé. Résultats dans `data/qpu_runs/`.

L'application produit les mêmes documents dans l'écran **Analysis**, en deux étapes : « Predict » donne en quelques secondes le verdict prédit par la base de benchmarks, puis « Verify and write the report » entraîne la configuration conseillée (moins d'une minute à 6 qubits ; deux à trois minutes avec les 5 partages d'un problème d'échantillons) et appelle `POST /projects/{id}/study`, qui ouvre la synthèse et le rapport complet dans un onglet prêt à imprimer en PDF (dans le navigateur du poste pour l'application de bureau) ; le modèle livré et `study.json` se téléchargent à côté. L'étude est gardée (table `studies`) et apparaît dans l'écran **Reports** : une carte par problème, ses études de la plus récente à la plus ancienne (trimestre, verdict, « changed » quand il diffère du précédent, client, machines, taille de la base), chacune rouvrable et téléchargeable sans rien recalculer. Chiffres et rendu sont dans `api/stochastiq_api/study/`, partagés avec le script ; les données de contexte (validation, régimes) sont lues dans `STUDY_DATA_DIR` (`../data` par défaut, copiées dans l'image Docker).

## Démonstration en mode local

En mode local, `scripts/seed_demo.py` ajoute au projet unique deux runs de diagnostic, trois problèmes (dont l'étude de cas du site, « Case study: asset returns, log-normal (6 variables) », que l'accueil de l'application propose en visite guidée), un ansatz personnalisé, deux entraînements et deux recommandations, sans créer de compte. L'option `--team` crée la démonstration du mode équipe décrite ci-dessous (à consulter avec `LOCAL_MODE=false`).

## Comptes de démonstration (mode équipe)

`scripts/seed_demo.py` crée le projet « University demo », 4 runs de diagnostic réels de petite taille, des commentaires, deux circuits épinglés, une machine sans clé, un problème de référence (gaussienne, 4 qubits), un problème importé en CSV, un ansatz personnalisé, un entraînement évalué sous bruit et une recommandation. Il crée aussi 4 comptes fictifs, tous avec le mot de passe `demo-stochastiq-2026` (affiché dans la sortie du script) :

| Compte | E-mail | Rôle | Titre |
|---|---|---|---|
| [Member 1] | membre1@example.test | Propriétaire | CEO |
| [Member 2] | membre2@example.test | Gestionnaire des machines | CTO |
| [Member 3] | membre3@example.test | Éditeur | Researcher |
| [Member 4] | membre4@example.test | Lecteur | Intern |

## Tests

```powershell
pytest                       # bibliothèque (depuis la racine)
cd api; pytest; cd ..        # API
cd web; npm test; npm run build
npx playwright install chromium; npx playwright test   # bout en bout, depuis web/
```

Les tests de bout en bout démarrent eux-mêmes une API (base et dossier de modèles temporaires, modèle de prédiction réduit entraîné au démarrage, environ une minute) et le front. Deux parcours :
- inscription, création d'un projet, diagnostic jusqu'au résultat, invitation d'un lecteur, qui voit le run mais ne peut pas en lancer ;
- problème de référence, ansatz personnalisé, entraînement, classement des ansatz (outil avancé), rapport imprimable, puis vérification à 390 px de large.

## Bibliothèque : démarrage rapide

```python
from stochastiq import build_ansatz, expressibility, gradient_variance_details

qc = build_ansatz("hardware_efficient", n_qubits=4, layers=3)
print(expressibility(qc, n_samples=1000, seed=0))  # plus bas = plus expressif
print(gradient_variance_details(qc, seed=0)["active_mean_variance"])
```

Autres fonctions :
- `compare` : plusieurs ansatz et plusieurs graines ;
- `gradient_scaling` et `fit_decay` : plateau stérile ;
- `hardware_cost` : coût de transpilation ;
- `ansatz_structure` : dessin d'un circuit ;
- `reference_distribution`, `from_samples`, `from_probabilities`, `problem_features` : distributions cibles ;
- `build_from_spec`, `load_qasm`, `validate_ansatz` : ansatz personnalisés ;
- `train_qcbm`, `classical_baselines` : entraînement et références classiques (marginales, Chow-Liu, modèle autorégressif, MPS, RBM, table exacte), à budget de paramètres égal avec `max_parameters` ;
- `noisy_probabilities`, `noisy_tvd` : bruit simulé (option `noise`).

```python
from stochastiq import build_ansatz, classical_baselines, reference_distribution, train_qcbm

cible = reference_distribution("gaussian", 4)
resultat = train_qcbm(build_ansatz("hardware_efficient", 4, 2), cible, loss="kl", max_iter=200, seed=0)
print(resultat["metrics"]["tvd"], classical_baselines(cible)["chow_liu"]["metrics"]["tvd"])
```

Le notebook [`examples/demo.ipynb`](examples/demo.ipynb) enchaîne ces appels.

## Les 7 ansatz

Définis d'après le rapport QCBM Lab, section 2.4 (détails dans la docstring de [`src/stochastiq/ansatz.py`](src/stochastiq/ansatz.py)). Les colonnes donnent le cas général pour n qubits et L couches :

| Nom (`build_ansatz`) | Affichage | Rotations par qubit | Entangleurs par couche | Paramètres | CNOT |
|---|---|---|---|---|---|
| `basic_entangler` | BasicEntangler | RX | anneau i → i+1 (un seul CNOT si n = 2) | L·n | n·L (L si n = 2) |
| `strongly_entangling` | StronglyEntangling | RZ, RY, RZ | i → i+r, r = (l mod (n−1)) + 1 | 3·L·n | n·L |
| `hardware_efficient` | HardwareEfficient | RY, RZ | chaîne i → i+1 | 2·L·n | (n−1)·L |
| `rotation_only` | RotationOnly | RY | aucun | L·n | 0 |
| `all_to_all` | AllToAll | RX, RY, RZ | toutes les paires i < j | 3·L·n | n(n−1)/2 · L |
| `brick_wall` | BrickWall | RY, RZ | paires paires, puis impaires en alternance | 2·L·n | ⌊n/2⌋ (couche paire), ⌊(n−1)/2⌋ (couche impaire) |
| `data_reuploading` | DataReuploading | RZ, RY, RZ | anneau i → i+1 | 3·L·n | n·L |

## Limites du prototype

- **Invitations** : par lien seulement, **sans e-mail**. Le propriétaire transmet lui-même le lien.
- **Machines** : **aucune clé de machine réelle** n'est stockée, et aucun calcul n'est envoyé à une vraie machine. Une entrée « fournisseur + libellé » est purement déclarative.
- **Données** : base **SQLite**, adaptée à un usage local ou de démonstration.
- **Calculs** : **pas de file de jobs externe**. 2 calculs au plus en même temps, 10 minutes au plus chacun, et un redémarrage de l'API interrompt les calculs en cours.
- **Comptes** : **pas de réinitialisation de mot de passe**, pas de vérification de l'adresse e-mail.
- **Sécurité** : **pas d'audit de sécurité**. Le jeton est conservé dans `sessionStorage`, avec le compromis documenté dans `web/README.md`.
- **Métriques** :
  - l'expressibilité est surestimée avec peu d'échantillons : ne comparez qu'à nombre d'échantillons égal ;
  - les conclusions sur le plateau stérile dépendent de l'observable (locale Z0 ou globale Z⊗n) et du nombre de couches, alors que le coût réel d'un QCBM est plutôt global ;
  - le bruit simulé repose sur trois profils paramétriques qui sont des ordres de grandeur, pas des calibrations de machines réelles ;
  - la transpilation est heuristique et dépend de la graine ;
  - aucun lien n'est démontré entre ces métriques et la qualité d'apprentissage.
- **Entraînement** : une seule initialisation par entraînement, en simulation (au plus 8 qubits).
- **IA de prédiction** : entraînée sur une grille de 2 296 configurations (82 problèmes, 2 à 8 qubits) ; les intervalles ne sont affichés que pour les cas où leur couverture a été vérifiée, ce qui exclut aujourd'hui les problèmes importés en CSV (famille jamais vue). Voir [`docs/PREDICTION.md`](docs/PREDICTION.md).
- **Quantique contre classique (v0.4)** : face à des modèles classiques d'au plus autant de paramètres (modèle autorégressif, réseau de tenseurs, machine de Boltzmann restreinte, table exacte), la meilleure configuration QCBM perd sur 49 des 50 problèmes de validation (3 à 6 qubits, distribution exacte). Sur 33 d'entre eux, elle a autant de paramètres que la table complète des probabilités. Voir [`docs/VALIDATION.md`](docs/VALIDATION.md), « Quantique contre classique ».
- **Recommandeur (v0.4)** : en validation leave-one-out sur 50 distributions de 7 familles, aucun moteur testé (plus proches voisins, une douzaine de variantes, modèle de prédiction V1) ne bat une règle fixe en premier choix. V0 propose donc d'abord la configuration de meilleur rang moyen sur la base : optimale dans 56 % des cas, comme la règle. Son classement trouve l'optimum parmi ses 6 premières propositions dans 88 % des cas, autant que celui de la règle. Machines simulées d'après des fiches génériques, coûts en ordres de grandeur. Voir [`docs/VALIDATION.md`](docs/VALIDATION.md).
- **Historique des études** : une étude n'est gardée que si elle est construite par un membre qui peut lancer des runs ; supprimer une étude est définitif.
- **Dashboard Streamlit** : il n'est pas étendu en v0.3 ; les phrases de lecture des nouvelles fonctions n'existent que dans l'application web.
- **Ansatz** : les 7 ansatz sont reconstruits d'après le rapport du projet. Ils sont vérifiés contre PennyLane si l'option `verify` est installée, mais pas contre le code d'origine de QCBM Lab.

## Hors périmètre

- Connexion à de vraies machines (IBM, Origin) et stockage de clés de machines.
- Envoi d'e-mails.
- Paiement.
- Mode multi-organisations.

## Feuille de route

Pistes envisagées après ce prototype, sans engagement :
- file de jobs externe et reprise des calculs après un redémarrage ;
- base PostgreSQL ;
- réinitialisation de mot de passe et envoi des invitations par e-mail ;
- cookie `HttpOnly` avec protection CSRF à la place de `sessionStorage` ;
- audit de sécurité ;
- comparaison avec le code d'origine des ansatz de QCBM Lab ;
- grille enrichie de distributions aléatoires, et « famille connue » définie par une distance entre caractéristiques de problèmes (voir `docs/PLAN_V0.3.md`).

## Citer ce travail

StochastiQ, prototype version 0.3.0 (bibliothèque `stochastiq` 0.2.0), dépôt StochastiQ_Lib : https://github.com/Ldvccc/StochastiQ_Lib.

## Licence

MIT, voir [`LICENSE`](LICENSE). Les évolutions sont listées dans [`CHANGELOG.md`](CHANGELOG.md).
