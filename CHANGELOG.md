# Historique des versions

## Non publié

### Toute distribution du client est une question métier ; import par formule (21 décembre 2026)
- **Règle de licence** : seuls les **exemples livrés** avec l'application (colonne `problems.example`, migration 0011) sont ouverts sans activation. Une forme de référence créée par le client compte désormais comme un CSV : sinon, décrire ses données par une forme toute faite (log-normale, gaussienne…) donnait verdict et rapport sans licence. La migration garde comme exemples les études de cas de la démonstration (« Case study: … ») ; les autres distributions de référence deviennent des questions à activer, leurs études restent consultables.
- **Exemples livrés** : l'application de bureau installe au premier lancement « Case study: asset returns, log-normal (6 variables) » (visite guidée de l'accueil) et « Example: two populations, bimodal (4 variables) », une seule fois (événement `examples_installed`).
- **Import par formule** (`POST /projects/{id}/problems/formula`, origine `formula`) : densité continue f(x), f(x, y) ou f(x, y, z) avec un intervalle par variable (même découpage et même encodage que les échantillons, intégrale de f sur chaque case), ou loi discrète p(k) sur k = 0 … 2^n − 1. Paramètres nommés, `^` pour la puissance, `where(condition, a, b)`, fonctions mathématiques usuelles et spéciales (erf, gamma, comb…). Évaluateur restreint (`api/stochastiq_api/formula.py`, arbre syntaxique filtré, jamais `eval`) ; refus explicites (fonction inconnue, valeurs négatives, infinies ou nulles partout). La même formule, même à une autre taille, est reconnue (empreinte) et peut être rattachée à sa question.
- **Interface** : onglets *CSV file*, *Formula* (modèles de départ : rendements log-normaux, mélange de deux gaussiennes, paire corrélée, nombre de défauts binomial) et *Reference shape*, chacun avec le champ « Business question » ; pastille *Example* et colonne *Origin* ; textes de la licence et de la documentation mis à jour.

### Écran Analysis : recommandation et étude en un seul parcours (21 décembre 2026)
- **Parcours en 3 étapes** : Problem, **Analysis**, Reports. *Analysis* réunit le conseil (« Is quantum worth it? ») et l'étude : 1. *Predicted verdict*, en quelques secondes, depuis la base de benchmarks, marqué comme prédiction ; 2. *Verify on my data and write the report* : la configuration conseillée est entraînée sur les données du client et comparée aux modèles classiques, le verdict devient mesuré (« Measured verdict on your data ») et les documents sont écrits. L'étude ne passe plus par le rapport imprimable.
- Moteur (V0 / V1) et seuil d'incertitude rangés dans *Advanced settings* ; la carte « Next configurations to run » (apprentissage actif, utile pour la base) ne reste que dans le rapport imprimable de la prédiction.
- Question non activée : l'écran le dit, renvoie vers la fiche du problème et ne lance pas la prédiction.
- Training, My ansätze et l'ancien écran Recommendation, renommé *Ansatz ranking* (classement de 2 à 7 ansatz), passent dans les outils avancés. Accueil, guide « Your first study in five steps », articles et liens de *Reports* (`analyse?problem=…`) mis à jour.

### Licence, questions métier et veille trimestrielle (19 décembre 2026)
- **Licence signée** : fichier `stochastiq-licence/1` signé Ed25519, vérifié hors ligne (`api/stochastiq_api/licensing.py`, clé publique seulement ; la clé privée et l'outil d'émission restent hors du dépôt). Routes `GET /licence` et `POST /licence` (propriétaire d'un projet en mode équipe). Obligatoire pour l'application installée et en production (`LICENCE_REQUIRED` pour forcer), facultative en développement. Sans licence valide, ou avec une édition sortie après la fin de la licence : plus de calcul (runs, recommandation, étude, réponse 403 explicite), tout le reste consultable.
- **Questions métier** (table `questions`, migration 0009) : un jeu de données, toutes tailles comprises. Un problème importé crée sa question ou se rattache à une question existante (`question_id` à l'import, ou `PATCH` du problème) ; `GET /projects/{id}/questions`, renommage. Chaque problème existant devient sa propre question à la migration. Une question est comptée quand le client l'**active** (voir plus bas), pour toute la durée de la licence (table `question_uses`, place non libérée par une suppression) ; les distributions d'exemple ne comptent jamais.
- **Activation explicite des questions** (migration 0010) : la recommandation, les runs sur un problème et l'étude exigent une question activée (`require_active`, 403 qui dit où l'activer et combien de places restent). Avant activation, gratuit et illimité : import, profil, **pré-diagnostic** (`GET /projects/{id}/problems/{pid}/precheck` : cas les plus proches de la base, couverture, taille par rapport aux tailles mesurées, échantillons par niveau ; ni verdict ni configuration). `POST /projects/{id}/questions/{qid}/activate` consomme une place (409 sans licence, 403 licence pleine) ; ensuite tout est illimité sur ces données : autres tailles, données rafraîchies, scénarios, modèle livré, réétude trimestrielle. Colonne `question_uses.activated_at` (ex-`first_study_at`).
- **Empreinte des données** (`problems.data_hash`, SHA-256 des lignes normalisées) : à l'import d'un fichier déjà importé sous une autre question, la réponse liste `same_data_as` et l'écran *Problems* propose de rattacher le problème à cette question.
- **Édition trimestrielle** : `data/edition.json` (`2026-Q4`), livré dans l'image Docker et l'installeur, renvoyé par `/health`, noté dans chaque étude (`studies.edition`), sur la couverture et dans la méthode du rapport.
- **Veille dans *Reports*** : études rangées par question métier (toutes tailles), colonne Édition ; bandeau « Edition … is installed, N questions were last studied with an older edition » et boutons « Re-study » qui refont l'étude de chaque taille avec les mêmes réglages, machines et client. Le déroulé d'une étude est partagé (`web/src/lib/study.ts`).
- **Interface** : écran *Licence* (titulaire, dates, compteur de questions, questions activées et pas encore activées, édition installée et ses notes, chargement du fichier), bandeau en tête de chaque écran quand les calculs sont désactivés ou que la licence se termine dans moins de 30 jours, licence et édition dans la barre d'état, champ « Business question » à l'import CSV et dans la fiche du problème. Fiche du problème : encart d'activation (« Activate this question (2 of 3 left) », confirmation) et carte *Pre-diagnostic* ; colonne *Status* dans la liste ; « not activated » dans les listes de problèmes des écrans de calcul. Guide « Your first study in six steps » (étape d'activation). Article de documentation « Licence and business questions » ; article *Reports* refait.
- Migration 0009 : la reconstruction de la table `problems` par SQLite ne coupe plus le lien des études gardées (liens relevés puis rétablis).

### Application 0.4.0 : nouvelle interface, base agrandie (19 décembre 2026)
- **Interface** : charte émeraude du site (logo de `docs/brand/`, accent `#2cc89c`), mise en page d'application. Barre du haut (logo, fil d'Ariane, recherche, documentation, compte en mode équipe), navigation à icônes par groupes (espace, parcours en 4 étapes numérotées, outils), contenu qui défile seul, barre d'état (moteur joignable, nombre de résultats de la base, version, mode hors ligne). Accueil refait : bandeau, quatre actions rapides, parcours et derniers calculs côte à côte. Boutons rectangulaires émeraude, typographie Segoe UI.
- **Documentation intégrée** (`/projects/{id}/docs`, `web/src/lib/docs.tsx`) : 15 articles en 4 groupes (démarrer, guides, référence, aide), repris de `site/docs.html` et du code, avec les chiffres de la base actuelle.
- **Recherche rapide** `Ctrl+K` : écrans et articles, au clavier.
- Graphiques : la série principale passe de l'ambre à l'émeraude `#1fae86` (palette revalidée : contraste, séparation pour les daltonismes). Schémas de circuits : rotations en émeraude.
- Application de bureau : icône tirée du logo (`docs/brand/logo-master.png`), écran de démarrage avec le logo. Les documents d'étude s'ouvrent dans le navigateur du poste (la fenêtre ne savait pas ouvrir l'adresse « blob: » : « Obtenir une application pour ouvrir ce lien ») ; `POST /desktop/documents`, protégé par un en-tête personnalisé. Les téléchargements libèrent leur fichier après une minute, pas immédiatement.
- Libellés « university prototype » / « in this prototype » retirés des rapports imprimables et de l'écran des machines ; la version de l'application les remplace.
- **Base du moteur** : les 55 problèmes métier de la campagne 2027-01 (4 à 8 qubits) y sont intégrés avec le protocole habituel (`scripts/build_results.py --applied`) : 9 184 lignes, 2 296 entraînements, 82 problèmes de 2 à 8 qubits (contre 3 024, 756 et 27 de 2 à 6). Modèle de prédiction V1 réentraîné. Sa validation d'extrapolation en taille teste désormais la plus grande taille de la base (8 qubits) après entraînement sur les plus petites (`qubits_extrapolation`, au lieu de « 2 à 5 vers 6 », devenu faux avec 7 et 8 qubits dans la base).
- Site : chiffres de la base mis à jour (Docs, démo, version chinoise) ; Validation et Investisseurs nuancent la victoire quantique à 8 qubits par les résultats à 9 et 10 qubits.
- **Historique des études (écran « Reports »)** : chaque étude Go / No-Go construite dans l'application est gardée avec ses documents (table `studies`, migration 0008 ; événement d'activité `study_built`). Routes `GET /projects/{id}/studies` (liste, filtre `problem_id`), `GET /projects/{id}/studies/{study_id}` (documents) et `DELETE` (droit « problems »). L'identifiant lisible reste unique dans le projet (`SQ-AAAAMMJJ-<problème>`, puis `-2`, `-3` le même jour). Un lecteur reçoit les documents, mais rien n'est gardé ; supprimer un problème garde ses études. L'écran range les études par problème, avec le trimestre (« Q4 2026 »), le verdict, la mention « changed » quand il diffère de l'étude précédente, le client, les machines et la taille de la base ; chaque étude se rouvre telle qu'elle a été remise (synthèse, rapport, `study.json`, modèle). « New study » ouvre la recommandation avec le problème choisi (`?problem=`). Article de documentation « Reports: the study archive ».
- **Couleurs uniformisées** : les rapports d'étude passent de l'ambre à l'émeraude, avec le logo en tête. Palette sur fond blanc revalidée pour les daltonismes : quantique `#10A37B`, classique `#1D4ED8`, machines `#C2410C` (le violet et le rose échouaient au test). Le verdict « NOT YET » est neutre (gris), seul « GO » est vert. Études du dépôt, étude d'exemple du site (PDF et aperçus) et documents clients LaTeX refaits aux mêmes couleurs ; démo du site : la machine IQM n'est plus en ambre.
- Documentation intégrée : l'article sur la comparaison des machines (« Hardware comparison ») décrit ce que fait vraiment l'outil (un entraînement sans bruit, puis évaluation sur chaque fiche, au même simulateur bruité).
- Installeur : `ChangesAssociations=yes`, pour que Windows rafraîchisse l'icône du raccourci après une mise à jour (sinon il garde l'ancienne icône en cache).

### Licence installée chez le client (v0.4, en cours)
- Plus de web app : la licence StochastiQ est un logiciel installé sur les machines du client (installeur Windows ou image Docker), activé par un fichier de licence signé et vérifié hors ligne, mis à jour chaque trimestre. Le modèle et ce qu'il reste à construire sont décrits dans `docs/LICENCE_INSTALLATION.md` ; ce qui existe aujourd'hui reste un prototype fonctionnel.
- Une seule offre payante : 15 000 € d'activation, une fois, puis 5 000 € par question métier et par an, 50 000 € par an au plus (illimité à partir de 10 questions). Une question métier = un jeu de données et ce qu'on veut en modéliser, toutes tailles en qubits comprises. Pages `license.html`, `index.html`, `zh.html`, `investors.html`, `docs.html`, `contact.html`, `demo.html` et `docs/PILOTE.md` alignées.
- Site : suppression de la page « Your data » ; la démo propose l'étude d'exemple actuelle au lieu de l'ancien rapport de benchmark.
- Site : plus de mention « prototype » (pied de page, page Licence, investisseurs, version chinoise). Positionnement : StochastiQ compare modèles quantiques et classiques et livre le meilleur des deux, entraîné sur les données du client ; les mises à jour pourront ajouter des modèles.
- Tests de l'application web : le test d'import d'échantillons laissait la fiche du problème créé s'afficher après sa fin, avec une réponse simulée incomplète, ce qui faisait échouer `npm test` sur GitHub. La réponse simulée est complète et la fiche n'est plus affichée ; la fiche tolère aussi l'absence de `source_params`.
- Site, `docs.html` : la limite « même qualité prédite sur toutes les machines » est remplacée par la prédiction propre à chaque machine, estimée par simulation du bruit et non mesurée.

### Site sur GitHub Pages et pitch (v0.4, en cours)
- `.github/workflows/pages.yml` : publication du dossier `site/` seul sur GitHub Pages (push sur `main` ou à la demande).
- Site : mode « site seul » (`SITE_ONLY` dans `config.js`, toujours actif sur une adresse en `.github.io`) qui masque les liens vers la démo et fait renvoyer le conseiller vers la page Contact ; le conseiller hors ligne cite 88 % (validation actuelle) au lieu de 84 %.
- `docs/PITCH.md` et `docs/StochastiQ_investor_pitch.pptx` : pitch investisseurs de 5 minutes (8 diapositives, notes de l'orateur), positionné sur le benchmark neutre des modèles quantiques.

### Rapport d'étude Go / No-Go (v0.4, en cours)
- `scripts/build_study.py` : livrable exportable de la piste A. Recommandation V0 sur simulateur et sur les fiches matériel demandées, entraînement réel de la configuration conseillée, références classiques à budget égal, lecture de la validation et des régimes ; rapport HTML autonome en anglais (graphiques SVG, mise en page A4), PDF par Chrome ou Edge sans interface, `model.json` (meilleur modèle classique qui apprend, hors table exacte) et `study.json`. Option `--csv` pour une distribution du client (format « chaîne de bits,probabilité »).
- Étude d'exemple dans `studies/sample-lognormal-6/` (log-normale à 6 qubits, verdict « NOT YET », classique aujourd'hui et quantique à suivre : la RBM de 69 paramètres est 21 fois plus précise que le QCBM de 72 paramètres). Le rapport ne donne aucun montant en euros : il parle de temps machine et de qualité.
- Bibliothèque : `rbm_baseline` renvoie ses poids (`weights`), pour livrer le modèle.
- Deux PDF au lieu d'un : `summary.pdf`, synthèse d'une page pour décider en une minute, et `report.pdf`, rapport complet refait (couverture, synthèse avec recommandations, six sections numérotées, en-têtes et numéros de page). Nouveaux graphiques : écart par issue, erreur prédite et mesurée, courbe d'apprentissage, erreur attendue par machine, temps machine. Le verdict est contrôlé sous cinq mesures d'erreur (variation totale, KL, Hellinger, MMD, marginales à deux variables). Chiffres et rendu dans `api/stochastiq_api/study/` (partagés avec l'application) ; `--from-json` refait les rapports d'une étude existante sans relancer le moteur.
- Dans l'application : le rapport imprimable du conseiller (« Printable report and PDF study ») a un encart « Benchmark study (PDF) » qui entraîne la configuration conseillée puis appelle `POST /projects/{id}/study` (recommandation recalculée côté serveur, run d'entraînement vérifié : même problème, même configuration) ; synthèse et rapport complet s'ouvrent dans un onglet prêt à imprimer, modèle livré et `study.json` téléchargeables. Réglage `STUDY_DATA_DIR` ; l'image Docker copie les trois fichiers de contexte.
- Site : l'étude de cas propose la synthèse et le rapport complet de l'étude d'exemple en téléchargement (`site/files/`, aperçus dans `site/images/study/`).
- **Mode échantillons** :
  - Bibliothèque : `split_samples` partage des échantillons bruts en entraînement et test, de façon reproductible.
  - Import CSV « samples » : nouveau paramètre `holdout` (0,1 à 0,5 ; champ « Held out for testing (%) », 30 % par défaut dans l'application). `probabilities` devient la distribution d'entraînement, et la nouvelle colonne `holdout_probabilities` (migration 0007) celle de la partie de test.
  - Étude : chaque modèle est mesuré sur la partie de test, histogramme d'entraînement compris. Le rapport donne le plancher du bruit d'échantillonnage et la robustesse par rééchantillonnage, et le verdict se fonde sur cette comparaison. `model.json` précise sur quoi l'erreur est mesurée.
  - Ligne de commande : `build_study.py --samples --ranges --holdout --example-data`.
  - Plusieurs partages : le paramètre `resplits` (0 à 9) du run d'entraînement refait le partage au hasard et réentraîne chaque modèle (`resplit_binned` dans la bibliothèque, à partir des comptes par case). L'étude moyenne les erreurs, fonde le verdict sur ces moyennes, compte les partages gagnés et ajoute le tableau partage par partage. Par défaut, 5 partages (`--splits`, et dans l'application).
  - Exemple : jeu de données généré (`scripts/make_example_samples.py`) et étude `studies/example-two-assets-6/`.
  - Départs bloqués : avec plusieurs partages, un partage dont l'erreur d'entraînement du QCBM dépasse 2 fois la médiane (et la médiane + 2 points) est relancé, jusqu'à 2 nouveaux départs ; on garde le meilleur sur l'entraînement. Le rapport le dit dans ses limites.
  - Données d'un circuit quantique (`scripts/make_quantum_samples.py`, `examples/data/quantum_circuit_samples.csv`, études `studies/quantum-circuit-6/`) : pour vérifier que l'étude sait dire GO. Résultat : NOT YET partout. À 6 qubits l'histogramme gagne sur échantillons, et même le circuit générateur ne se réapprend pas (erreur d'entraînement d'environ 8 %).
  - Taille d'échantillon : jeu de 10 000 jours (`examples/data/two_assets_daily_returns_10000.csv`), études `studies/sample-size/` (1 000, 3 000, 10 000) et `scripts/explore_sample_size.py` (6 et 8 qubits, 5 partages, histogramme lissé et KDE en plus des références ; résultats dans `data/exploration/sample-size/`).
- Rapport, correction : en mode distribution exacte, le verdict suit désormais l'entraînement réel (et plus seulement l'erreur prédite par le recommandeur) ; il ne peut plus afficher GO quand un modèle classique de même taille fait mieux.
- `scripts/run_on_ibm_qpu.py` : exécute le circuit conseillé et entraîné sur une vraie machine IBM (clé API à renseigner) et compare l'erreur mesurée à l'estimation de l'IA, à la simulation sans bruit et à la machine simulée d'après la fiche ; `--fake` pour une répétition sans clé. Résultats dans `data/qpu_runs/`.
- Prédiction sur une machine sans benchmark (fiche seule) : elle est désormais propre à chaque machine. Erreur prédite = prédiction idéale + 0,5 × l'erreur qu'ajoute le modèle de bruit de la fiche au circuit, mesurée sur 3 jeux d'angles aléatoires (`sheet_noise`, en cache), sur les 6 meilleurs candidats. Avant, toutes les machines recevaient la même prédiction, alors que l'écart réel moyen entre machines pour un même circuit est de 7,3 points. Calibration sur 80 entraînements simulés (5 problèmes, 4 circuits, 4 fiches) : erreur absolue moyenne 1,9 point, corrélation 0,95 ; en laissant chaque problème de côté, coefficient de 0,47 à 0,58 et 2,8 points d'écart-type, ajoutés à l'incertitude. La note le dit et demande une confirmation sur la vraie machine.
- `build_study.py --from-json` met aussi à jour le verdict enregistré dans `study.json` quand l'analyse a changé (l'étude `quantum-circuit-6/exact` gardait « GO » dans son `study.json` alors que ses rapports disaient « NOT YET »).
- Rapport : la phrase sur le bruit dit maintenant qu'elle compare deux prédictions du moteur (« its noiseless prediction ») ; elle pouvait sembler contredire l'erreur mesurée à l'entraînement affichée à côté. Toutes les études d'exemple sont refaites.
- Site : la démo et la documentation renvoient à l'étude d'exemple actuelle (`files/stochastiq-sample-study-*.pdf`) ; l'ancien rapport du conseiller (`data/demo/sample-report-lognormal-64-levels.pdf`, base de 3 024 benchmarks) est retiré. `docs/PILOTE.md` : courriel pour proposer à 2 ou 3 équipes un essai du tableau de bord sur leurs propres données.
- Papier : section « Learning from samples » (variance entre partages, échec d'optimisation à 8 qubits, plusieurs départs, données d'un circuit quantique), tableau 6 ; chiffres produits par `paper/scripts/sample_numbers.py`.
- Rapport :
  - une erreur bien plus grande que les autres (variables binaires indépendantes) n'écrase plus l'échelle du graphique en barres : sa barre est coupée ;
  - « about the same » au lieu de « 1.0× » ;
  - correction de « equivalent ahead under ».

### Prototype simple (v0.4, en cours)
- **Mode local par défaut** (`LOCAL_MODE`, vrai par défaut, `ENV=dev` seulement) : utilisateur et projet uniques créés au démarrage, session sans mot de passe (`POST /local/session`, 404 hors mode local). Le projet local partage ses résultats avec l'IA.
- **Web** : plus d'écrans de connexion, de projets, d'équipe ni d'invitations en mode local ; menu en 4 étapes (Problème, Ansatz, Entraînement, Recommandation) et outils avancés repliés (Diagnostic, Comparateur, Catalogue des ansatz, Plateau stérile, Historique des calculs) ; page d'accueil qui explique le parcours ; commentaires, circuits épinglés et machines masqués.
- **Mode équipe conservé** : `LOCAL_MODE=false` rétablit l'interface v0.3 à l'identique ; les tests de l'API et les tests de bout en bout s'exécutent dans ce mode.
- `scripts/seed_demo.py` : démonstration dans le projet local, option `--team` pour le mode équipe.

### Base de benchmarks (v0.4, en cours)
- Table `benchmark_runs` (migration 0006) en colonnes typées : configuration (ansatz, perte, optimiseur, couches, qubits, tirages, graine, hyperparamètres), descripteurs de la distribution (famille, entropie, information mutuelle moyenne et maximale), mode (idéal, bruité, QPU), backend, snapshot de calibration, fidélité, TVD, KL, durée, temps QPU, portes à 2 qubits et profondeur après transpilation. Voir `docs/BENCHMARKS.md`.
- Chaque run d'entraînement réussi y ajoute ses lignes ; le résultat d'un entraînement porte désormais sa durée (`timing`).
- `scripts/import_benchmarks.py` : import idempotent de la base de résultats, d'un export CSV ou d'un run en JSON ; export CSV ou Parquet.
- Routes `GET /projects/{id}/benchmarks` et `/benchmarks/summary`.
- Bibliothèque : `distribution_descriptors` (ajoute l'information mutuelle maximale), `classical_fidelity` et `fidelity_from_hellinger`.

### Robustesse du benchmark (v0.4, en cours)
- Bibliothèque `stochastiq.backends` : fiches matériel génériques (types IBM Heron, IonQ Aria, IQM Garnet, Rigetti Ankaa ; ordres de grandeur, pas des calibrations réelles), compilation vers les portes natives, simulateur bruité commun paramétré par la fiche (relaxation thermique et dépolarisation, lecture), dérive simulée, temps machine et coût estimés. Voir `docs/ROBUSTESSE.md`.
- Run `hardware_compare` : entraînement idéal puis évaluation sur 1 à 4 machines, mêmes tirages et mêmes graines, répétitions (moyenne ± écart-type), instabilité au-delà d'un seuil réglable ; chaque répétition est enregistrée dans la base de benchmarks avec son snapshot de calibration. Route `GET /hardware-profiles`.
- `scripts/repeat_benchmark.py` : répétitions espacées dans le temps d'une configuration, horodatées, avec verdict de stabilité.
- Web : écran « Comparaison de matériels » (outils avancés), avec l'avertissement sur les limites de comparabilité entre fabricants, export CSV et impression.

### Moteur de recommandation (v0.4, en cours)
- Interface commune `Recommender.recommend(distribution, contraintes)` : configuration (ansatz, couches, perte, optimiseur, matériel), TVD prédite, incertitude, justification, alternatives ; « Données insuffisantes, lancez un benchmark sur vos données. » au-delà du seuil d'incertitude. Voir `docs/RECOMMANDATION.md`.
- V0 : plus proches voisins sur les descripteurs des distributions de la base de benchmarks. V1 : modèle de prédiction v0.3 avec l'intervalle CQR comme incertitude, fiches matériel approchées par un profil de bruit.
- Apprentissage actif : prochaines configurations à exécuter par incertitude / coût décroissant. Pas d'apprentissage par renforcement.
- Route `POST /projects/{id}/recommend` ; la base de benchmarks est amorcée au démarrage avec la grille de référence (`BENCHMARKS_SEED_CSV`).

### Compromis qualité / coût (v0.4, en cours)
- Front de Pareto qualité (TVD, fidélité) / coût (temps machine, euros estimés, tirages, évaluations de circuits) entre les configurations conseillées sur un ou plusieurs matériels ; curseur performance ↔ économie (somme pondérée normalisée) qui choisit le point du front.
- Tolérance : si le gain du QCBM sur la meilleure méthode classique, ou d'une machine sur le simulateur, est sous la tolérance, la recommandation est le classique ou le simulateur, et l'explication le dit.
- Web : panneau « Le quantique vaut-il le coup ? » en tête de l'écran Recommandation, nuage du front, rapport imprimable du conseil (`rapport?conseil=…`) avec l'avertissement de comparabilité quand des fiches matériel sont utilisées.

### Validation du recommandeur (v0.4, en cours)
- Bibliothèque : `gaussian_mixture` (mélange de k gaussiennes), hors des distributions de la grille du modèle de prédiction.
- `ml/validation.py` : 24 distributions de validation (gaussiennes et mélanges, 3 à 6 qubits), espace de recherche exhaustif (7 ansatz × 1 à 3 couches × KL/MMD × Adam/SPSA/COBYLA), leave-one-out du recommandeur V0 : top-1, top-k, regret en TVD et en fidélité, entraînements et circuits évités, comparés à une règle fixe et au hasard.
- `scripts/validate_recommender.py` : `build` (grille exhaustive avec reprise, estimation de durée et arrêt au-delà de 2 h sans `--yes`), `evaluate` (CSV par problème, `summary.json`, tableau Markdown, trois figures). Voir `docs/VALIDATION.md`.
- Route `GET /projects/{id}/recommend/validation` ; section « Validation » dans le rapport imprimable du conseil et rappel de la fiabilité mesurée sous le verdict.
- Jeu de validation varié (`--suite diverse`, 26 problèmes : log-normales, Ising, bits indépendants, distributions creuses aléatoires, Bars-and-Stripes) et jeu complet de 50 problèmes (`--suite all`, par défaut, 6 300 entraînements) : V0 n'y bat pas la règle fixe en premier choix (48 % contre 56 %, regret égal), son classement trouve l'optimum en 6 essais dans 84 % des cas. Estimation de durée par la médiane (robuste aux mises en veille), coût en circuits de la configuration recommandée et de la règle.


### Ordre des propositions du recommandeur (v0.4, en cours)
- V0 propose d'abord la configuration de meilleur rang moyen sur la base de benchmarks, puis, en alternance, la meilleure à même taille et la suivante au rang moyen (`ranking="hybrid"`, par défaut). La TVD prédite, l'incertitude et « données insuffisantes » restent celles des plus proches voisins ; `ranking="knn"` rétablit l'ordre d'origine.
- Validation (50 problèmes) : premier choix optimal dans 56 % des cas au lieu de 48 %, à égalité avec la règle fixe ; optimum parmi les 6 premières propositions dans 88 % des cas au lieu de 84 %. La règle fixe est désormais évaluée en top-k, en suivant son classement.
- `scripts/explore_rankings.py` (une douzaine d'ordres, réglages par leave-one-out imbriqué) et `scripts/evaluate_v1_recommender.py` (V1 face à la règle) : aucun ne bat la règle de façon significative. `evaluate --ranking knn` reproduit les chiffres d'origine (`data/validation/v0-knn/`).
- Web, site et conseiller : V0 est décrit comme « benchmark database (best average rank, then same size) » ; pages Validation, Accueil, Investisseurs et Étude de cas mises à jour.

### Exploration des régimes (v0.4, en cours)
- `scripts/explore_regimes.py` : QCBM contre références fortes à budget égal, de 4 à 12 qubits et avec N = 100 à 10 000 échantillons ; résultats dans `data/exploration/regimes/`. Voir `docs/REGIMES.md`.
- Le classique gagne sur toutes les distributions classiques, sans que l'écart se resserre avec n ; le QCBM n'est devant que sur une distribution produite par un circuit (témoin) ; pas d'avantage avec peu de données.
- `docs/PISTES.md` : pistes d'entreprise tirées de ces mesures.

### Références classiques fortes (v0.4, en cours)
- Bibliothèque : `autoregressive_baseline` (régressions logistiques), `mps_baseline` (réseau de tenseurs en machine de Born), `rbm_baseline` (machine de Boltzmann restreinte, vraisemblance exacte), `exact_table_baseline` et `best_baseline`. `classical_baselines(target, max_parameters=…)` dimensionne MPS et RBM pour tenir dans le budget et ne donne la table exacte que si elle y tient. Dépendance explicite à `scipy`.
- API : chaque comparaison au classique se fait à budget de paramètres égal à celui du circuit : entraînement, verdict de la recommandation (budget propre à chaque ansatz), compromis qualité / coût (mis en cache) et comparaison de matériels. Explication sans pourcentage quand la méthode classique reproduit la cible.
- Validation (`scripts/compare_classical.py`, `data/validation/classical/`) : la meilleure QCBM perd sur 49 problèmes sur 50 face aux références fortes de même taille, contre 46 victoires face aux références simples. Le « 44 sur 50 » publié auparavant était une erreur de décompte.
- Web : libellés des nouvelles références, phrases qui citent le budget ; site : étude de cas réécrite avec les sorties réelles (verdict classique), section « Quantum vs classical » de la page Validation et page Investisseurs.

### Site vitrine et conseiller en ligne (v0.4, en cours)
- `site/` : site statique (accueil, blog, équipe) au style sombre, sans dépendance ni police externe. Voir `site/README.md`.
- Conseiller en chat sur l'accueil (`site/chat.js`) : l'entreprise décrit son problème en français, le conseiller en déduit la forme de la distribution, le nombre de variables, les machines visées, la priorité qualité ou coût et la tolérance, pose une question s'il manque une information, puis interroge l'API locale (`POST /local/session`, création du problème, `POST /recommend`) et rend le verdict. Analyse par règles, pas de modèle de langue ; réponse générique si l'API ne répond pas.
- Bouton « Get in touch » en haut à droite de chaque page, vers la démo (application web) ; blog réécrit en anglais avec trois retours d'événements à Shanghai (Hongqiao Tech Week, S-Tron, GREENEXT).
- **Prototype au design du site** : thème sombre (noir, accent ambre, cartes bordées, boutons en pilule, titres en sans système 900, polices système à la place de Google Fonts), graphiques et schémas de circuits aux mêmes couleurs (palette validée pour la vision des couleurs sur fond sombre), bouton « Back to site » en haut de la barre latérale (`VITE_SITE_URL`). Corrigé : les seuils d'incertitude (conseil) et d'instabilité (comparaison de matériels) refusaient leur valeur par défaut à la soumission (`step` incompatible avec `min`).
- **Interface en anglais** : site (accueil, blog, équipe, conseiller en chat, qui comprend aussi le français), application web (tous les écrans, nombres au point décimal), messages de l'API (erreurs, explications de la recommandation et du compromis, libellés des rôles, des droits, des topologies, des distributions et des fiches matériel) et de la bibliothèque `stochastiq`. Restent en français : commentaires du code, noms de routes (`/problemes`, `/entrainement`…), valeurs techniques de l'API (`faible`/`moyen`/`fort`, `simulateur_ideal`, `fiche:`), noms des problèmes de validation, tableau de bord Streamlit, scripts et documentation.
- API : `CORS_ORIGIN` accepte plusieurs origines séparées par des virgules ; la première reste l'adresse des liens d'invitation.
- **Site prêt pour des investisseurs** : nouvelles pages Validation (méthode, résultats par taille et par famille, limites, données à télécharger dans `site/data/validation/`, graphique top-k généré depuis `summary.json`), Case study (log-normale à 6 qubits, sorties réelles de l'API : recommandation, entraînement de contrôle, coûts matériel), Investors (imprimable en une page A4), Contact (formulaire qui ouvre la messagerie du visiteur, adresse dans `site/config.js`) et Legal & privacy ; page Team avec les cinq membres (rôles, parcours, photos et LinkedIn facultatifs) ; bandeau « Seen at » ; dates et liens des trois événements sur le blog, articles du plus récent au plus ancien ; « StochastiQ » partout (l'article S-Tron disait « QReady ») ; perspectives de l'article Hongqiao présentées comme feuille de route. Favicon, image de partage (`og.png`), descriptions et balises Open Graph sur chaque page ; navigation commune avec « Try the demo » et « Get in touch » (vers la page Contact).
- `site/config.js` : adresses de la démo et de l'API (ports locaux, ou sous-domaines `demo.` et `api.` du domaine en production) et adresse de contact, au même endroit pour toutes les pages. Le conseiller supprime le problème temporaire qu'il crée dès qu'il a répondu.
- **Mise en ligne** (`deploy/`) : `docker-compose.prod.yml` avec Caddy (HTTPS automatique) pour le site, la démo (`demo.`) et l'API (`api.`), `Caddyfile`, `.env.prod.example` et guide `DEPLOY.md`. API : option `PUBLIC_DEMO` (faux par défaut) qui autorise le mode local hors `ENV=dev` pour une démo publique assumée, avec un `SECRET_KEY` fort toujours exigé. Image web : argument de build `VITE_SITE_URL`.
- Démonstration : `seed_demo.py` crée en plus l'étude de cas du site (problème, entraînement de la configuration conseillée, recommandation) ; noms visibles en anglais. Application : visite guidée de cet exemple sur l'accueil quand il est présent, favicon et description.

### Corrigé
- Recommandation : un ansatz déjà entraîné dans le projet, dont seule la dégradation sous bruit est prédite, pouvait encore être proposé à l'entraînement ; il ne l'est plus.
- Recommandation et rapport : quand le budget ne permet pas d'entraîner tous les ansatz encore ouverts, la phrase le dit (nombre d'ansatz ouverts, nombre d'entraînements permis, ansatz restant à départager).
- Rapport : le diagnostic léger (200 échantillons) est signalé comme indicatif et sans effet sur la prédiction.

## 0.3.0 (2026-11-08)

Un client apporte sa distribution et ses ansatz, les entraîne en simulation, avec ou sans bruit, les compare à des méthodes classiques simples, et obtient une prédiction et une recommandation. API et application web en version 0.3.0, bibliothèque `stochastiq` en version 0.2.0 (toujours sans dépendance web).

### Dérogations validées par l'auteur
- **Périmètre** : l'entraînement de QCBM en simulation et le bruit simulé (qiskit-aer) entrent dans le périmètre.
- **Dashboard Streamlit** : il n'est pas étendu. Les phrases de lecture des nouvelles fonctions (entraînement, bruit, recommandation) n'existent que dans l'application web.
- **Verdict de la recommandation** (jalon 8) : une valeur mesurée n'est plus traitée comme un intervalle de largeur nulle. Règle des 10 % pour une valeur mesurée (sinon « Équivalent au classique (écart inférieur à 10 %) »), règle des bornes pour une prédiction avec intervalle, marge de 2 × l'erreur moyenne de validation pour une prédiction sans intervalle (verdicts « probablement »). Même règle des 10 % pour la phrase de l'écran Entraînement. Détails : `docs/PREDICTION.md`.
- **Critère de l'IA de prédiction** (jalon 6) : le critère initial, qui mélangeait précision et intervalles, est séparé en deux. La valeur centrale du modèle est retenue si son gain sur la meilleure référence atteint 20 % ; l'intervalle est calibré par CQR et n'est affiché que si sa couverture mesurée, pour un cas comparable, est entre 70 % et 90 %. Résultats avant et après : `docs/PREDICTION.md`.

### Bibliothèque (`stochastiq` 0.2.0)
- `distributions` : six distributions de référence (gaussienne, bimodale, log-normale, uniforme, Bars-and-Stripes, Boltzmann d'Ising), imports d'échantillons et de probabilités, caractéristiques d'un problème.
- `custom_ansatz` : ansatz par spec JSON (rotations, motif d'intrication, CNOT choisis) ou par texte OpenQASM 3 (option `qasm3`), validation des portes et des tailles, structure pour le dessin.
- `training` : entraînement QCBM (pertes KL, MMD et TVD ; optimiseurs Adam, SPSA et COBYLA ; probabilités exactes ou par tirages ; graine), métriques KL, TVD et Hellinger.
- `baselines` : marginales indépendantes et arbre de Chow-Liu.
- `noise` (option `noise`, qiskit-aer) : profils faible, moyen et fort ou personnalisé, probabilités bruitées sur le circuit transpilé (ligne, anneau, complète), TVD moyenne idéal / bruité, comptes de portes et fidélité par comptage.
- `circuit_features` ; `gradient_scaling` accepte un constructeur de circuit ; probabilités en lot exposées sans changer les résultats existants.
- Qiskit 1.3 au minimum.

### API (0.3.0)
- Problèmes : distributions de référence ou import CSV (1 Mo et 100 000 lignes au plus, texte non conservé), droit `problems` (éditeur), événement `problem_added`.
- Ansatz personnalisés (spec ou OpenQASM 3, jamais de code Python), droit `custom_ansatz` (éditeur) ; les runs acceptent `{"custom_id": n}`, résolu en contenu complet pour rester reproductibles.
- Runs `training` (avec évaluation facultative sous bruit), `noise` et `recommendation` ; carte « Dégradation sous bruit » dans le diagnostic.
- Base de résultats (`results`, migration 0005), alimentée par les runs réussis et par la grille de référence ; jamais de probabilités brutes. Partage des résultats d'un projet avec l'IA (`share_results`, faux par défaut, propriétaire).
- IA de prédiction (`api/stochastiq_api/ml/`, scikit-learn et joblib) : TVD finale et dégradation sous bruit, quatre validations, intervalle CQR ; `POST /projects/{id}/predict` (409 sans modèle).
- Recommandation : classement de 2 à 7 ansatz, entraînements existants prioritaires, références classiques, verdict selon la nature de la preuve (mesure, intervalle ou marge), ansatz à entraîner pour trancher.
- Processus de calcul créés par `spawn` sur toutes les plateformes (sous Linux, `fork` bloquait un routage Qiskit après une transpilation dans le processus de l'API).
- Message de durée maximale construit à partir de `RUN_TIMEOUT_SECONDS` ; réglage `MODELS_DIR`.

### Application web (0.3.0)
- Écrans Problèmes, Mes ansatz, Entraînement (courbe de perte en échelle logarithmique, distribution apprise, quantique contre classique, évaluation sous bruit), Recommandation et Rapport imprimable (CSV et JSON).
- Carte « Dégradation sous bruit » dans le Diagnostic ; ansatz personnalisés proposés dans les formulaires existants ; partage des résultats avec l'IA sur la page du projet.

### Données, scripts et déploiement
- `scripts/build_results.py` : grille de référence (7 ansatz × distributions × 2 à 6 qubits × 1 à 4 couches, entraînement exact puis 3 profils de bruit), reprise, `--measure`, `--limit`, `--export` ; export `data/results_grid.csv` (3024 lignes).
- `scripts/train_predictor.py` : validations et entraînement de l'IA ; option `--layers` pour un modèle réduit.
- Le conteneur de l'API et `scripts/seed_demo.py` entraînent le modèle de prédiction s'il est absent de `MODELS_DIR`.
- Démo enrichie : problème de référence, problème CSV, ansatz personnalisé, entraînement, recommandation.
- Playwright : nouveau parcours de recommandation ; les tests de bout en bout entraînent un modèle réduit dans un dossier temporaire.
- Documentation : `docs/PREDICTION.md`, et mise à jour du README, de `API.md`, `ROLES.md`, `METRIQUES.md`, `ARCHITECTURE.md` et des deux rapports.

## 0.2.0 (2026-11-06)

Prototype web complet. La bibliothèque `stochastiq` reste en version 0.1.0, sans dépendance web.

### API (`api/`)
- FastAPI, SQLAlchemy 2, SQLite et Alembic (migrations appliquées au démarrage).
- Comptes : mots de passe d'au moins 10 caractères, hachés en argon2id ; JWT signés et valables 12 heures ; refus de démarrer avec le secret par défaut hors développement ; CORS limité au front ; jetons d'invitation masqués dans les journaux.
- Projets, membres et 4 rôles (lecteur, éditeur, gestionnaire des machines, propriétaire), avec une matrice de droits servie par `GET /roles`. Le dernier propriétaire est protégé, et les projets sont isolés (404 pour un non-membre).
- Invitations par lien valable 7 jours, sans envoi d'e-mail.
- Runs `diagnostic`, `compare`, `scaling` et `hardware` exécutés hors processus : 2 calculs au plus, 10 minutes au plus, bornes de calcul validées, 2 runs en cours au plus par utilisateur, runs orphelins repris au démarrage.
- Commentaires, fil d'activité, circuits épinglés, machines « fournisseur + libellé » sans aucune clé stockée.
- Catalogue des ansatz, structure de circuit et statistiques, topologies.

### Application web (`web/`)
- React, Vite, TypeScript, React Router, Recharts ; charte StochastiQ en variables CSS, contrastes d'au moins 4,5:1, cibles tactiles de 44 px, affichage correct jusqu'à 390 px de large.
- Écrans Connexion, Inscription, Projets, Projet (Activité, Circuits épinglés, Runs, Membres), Équipe (rôles, titres, invitations par lien, matrice des droits) et acceptation d'invitation.
- Écrans Diagnostic, Comparateur (front de Pareto), Ansatz (schéma SVG), Plateau stérile (échelle logarithmique, coûts local et global), Jobs et matériel (runs, coût de transpilation, machines) et détail d'un run.
- Règles de lecture copiées du dashboard Streamlit, export CSV, nombres en notation française.
- Actions interdites par le rôle désactivées avec une explication, jamais masquées.

### Déploiement et documentation
- `docker-compose.yml` (API avec healthcheck et volume SQLite, front servi par nginx), Dockerfiles, `.env.example`.
- `scripts/seed_demo.py` : comptes, projet et runs de démonstration.
- `docs/ARCHITECTURE.md`, `docs/ROLES.md`, `docs/API.md` ; README mis à jour (lancement PowerShell et Docker, limites, feuille de route).
- Tests : API (pytest), front (Vitest et React Testing Library), bout en bout (Playwright).

## 0.1.0 (2026-11-06)

Première version du prototype.

### Ansatz
- Les 7 ansatz de QCBM Lab, reconstruits d'après le rapport du projet (section 2.4) : `basic_entangler`, `strongly_entangling`, `hardware_efficient`, `rotation_only`, `all_to_all`, `brick_wall`, `data_reuploading` (`build_ansatz`, `list_ansatz`).
- Description structurée d'un ansatz en colonnes de portes, pour le dessiner (`ansatz_structure`).
- Vérification contre PennyLane (option `verify`) : gabarits `BasicEntanglerLayers` et `StronglyEntanglingLayers`, et circuits de référence en portes PennyLane pour les autres.

### Métriques
- Expressibilité de Sim et al. (2019) et histogramme des fidélités comparé à la référence de Haar (`expressibility`, `fidelity_histogram`).
- Capacité d'intrication de Meyer-Wallach (`entangling_capability`).
- Variance du gradient par la règle du décalage de paramètre, calculée pour chaque paramètre, avec les observables `Z0` (coût local), `Zmean` et `Zall` (produit des Z, coût global). Sorties : moyenne sur tous les paramètres, moyenne sur les paramètres actifs, part des paramètres inactifs (`gradient_variance`, `gradient_variance_details`).
- Statistiques de circuit : profondeur, portes à 2 qubits, portes par type (`circuit_stats`).
- Comparaison de plusieurs ansatz en `pandas.DataFrame`, avec moyenne et écart-type sur plusieurs graines (`compare`). Front de Pareto (`pareto_front`).

### Coût matériel
- Transpilation hors ligne sur les topologies ligne, anneau, complète et heavy-hex (`hardware_cost`, `list_topologies`). Trois niveaux de mesure (circuit d'origine, traduction vers les portes de base, routage) et surcoût du routage isolé.

### Plateau stérile
- Variance du gradient en fonction du nombre de qubits, à profondeur fixe ou proportionnelle (`gradient_scaling`). Ajustement exponentiel avec facteur par qubit et R² (`fit_decay`).

### Dashboard
- Dashboard Streamlit local (`streamlit run dashboard/app.py`), en français, aux couleurs StochastiQ. Cinq onglets : Diagnostic, Comparateur (avec le nuage de Pareto), Ansatz, Matériel et Plateau stérile.
- Phrases de lecture générées à partir des chiffres, avec des seuils explicites. Avertissement sous 1000 échantillons, virgule décimale, export CSV des tableaux.

### Documentation
- `README.md`, `docs/METRIQUES.md` et le notebook `examples/demo.ipynb`.
