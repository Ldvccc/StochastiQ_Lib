# Campagne « problèmes métier » (lancée le 18 décembre 2026)

Document interne. Il décrit ce qui a été lancé, pourquoi, comment le refaire et ce qu'on en tire. Les chiffres viennent des fichiers générés (`data/campaign-2027-01/analysis/report.md`) : ne pas les recopier à la main ailleurs sans les relire là.

## Pourquoi cette campagne

La base de décembre (50 problèmes de 3 à 6 qubits) est faite de formes mathématiques : gaussiennes, mélanges, log-normales, Ising, Bars-and-Stripes. Elle a deux limites :

1. **En entretien, elle ne parle à personne.** Un risk manager ne se reconnaît pas dans « mélange à 3 composantes ».
2. **Elle s'arrête à 6 qubits.** Les machines visées ont plus de qubits, et on ne savait pas si le conseiller restait bon au-delà.

La campagne ajoute **10 familles métier, de 4 à 8 qubits**, et vérifie trois choses :

- le conseiller, entraîné sur la base de décembre, se débrouille-t-il sur des problèmes d'un genre nouveau ?
- agrandir la base l'aide-t-il ?
- le QCBM bat-il les modèles classiques sur certaines de ces familles, et lesquelles ?

## Les familles et ce qu'on peut en dire en entretien

Toutes les cibles sont des **modèles de référence du métier avec des paramètres plausibles**. Ce ne sont **ni des données de clients ni des données de marché**. Il faut le dire tel quel : « c'est le modèle standard de votre métier, pas vos données ». Le code est dans `api/stochastiq_api/ml/applied.py`. Tout est calculé exactement (sans tirage aléatoire), donc relancer redonne les mêmes cibles.

| Famille (`family`) | Pour qui | Ce que c'est | Phrase d'entretien |
|---|---|---|---|
| `credit_defaults` (deux variantes) | Banque, risque de crédit | Défauts de n emprunteurs, modèle de Vasicek à un facteur (celui de Bâle II), probabilités de défaut de 3 à 15 %, corrélation d'actifs 0,15 puis 0,50. Chaque qubit est un emprunteur. | « Quelle est la probabilité que plusieurs emprunteurs fassent défaut en même temps ? » |
| `fat_tailed_returns` | Asset management, risque de marché | Rendement journalier, loi de Student à 3 degrés de liberté, classes de −6 à +6 (les queues vont dans les classes extrêmes). | « Les krachs sont plus fréquents que ne le dit la loi normale. » |
| `regime_returns` | Idem | Deux régimes : calme (85 %) et crise (15 %, moyenne négative, volatilité 2,5 fois plus forte). | « Le marché n'a pas un seul comportement. » |
| `two_asset_returns` | Gestion de portefeuille | Loi jointe de deux rendements (Student bivariée, 4 degrés de liberté, corrélation 0,6). L'actif A est sur les qubits de poids fort. | « Quand l'un chute, l'autre suit-il ? » |
| `insurance_aggregate_loss` | Assurance, Solvabilité II | Charge annuelle de sinistres : nombre de sinistres de Poisson (3 par an en moyenne), coût log-normal, calcul exact par la récursion de Panjer, tronqué à 25 unités. | « La distribution de la charge annuelle, dont on tire le capital à 99,5 %. » |
| `energy_load` | Énergie, réseaux | Charge horaire sur un an : pointe d'hiver, pointes de 8 h et 19 h, creux de nuit, bruit. | « Combien d'heures par an le réseau est-il à tel niveau de charge ? » |
| `demand_counts` | Logistique, distribution | Demande journalière d'un article, binomiale négative (plus dispersée qu'une loi de Poisson). | « Combien de stock garder pour ne pas être en rupture ? » |
| `market_basket` | Commerce | Achat ou non de n produits, trois segments de clients (modèle à classes latentes). Chaque qubit est un produit. | « Quels produits sont achetés ensemble ? » |
| `random_quantum_circuit` | Physique, fabricants de QPU | Mesures d'un circuit quantique aléatoire en briques (3 couches de portes à 2 qubits tirées au hasard). Ce circuit ne fait partie d'aucun des 7 ansatz du catalogue, donc n'en avantage aucun. | « Des données qui viennent d'un processus quantique : c'est là que le QCBM devrait avoir sa chance. » |
| `quantum_ising_ground_state` | Chimie, matériaux | Mesures (base Z) de l'état fondamental d'une chaîne d'Ising quantique au point critique, calculé exactement. | « Les mesures d'une simulation de matériau. » |

Cela fait 11 problèmes par taille (le crédit a deux variantes), à 4, 5, 6, 7 et 8 qubits, soit **55 problèmes**. On n'a pas fait 3 qubits : à cette taille, des dizaines de configurations sont ex aequo et le test apprend peu.

## Protocole

Il est identique à celui de décembre, pour que les deux bases se comparent :

- **126 configurations** par problème : 7 ansatz × 1 à 3 couches × pertes KL et MMD × optimiseurs Adam, SPSA et COBYLA ;
- simulation exacte, 200 itérations, pas de 0,1 ;
- **3 graines** (0, 1, 2), soit 20 790 entraînements ; la qualité d'une configuration est la TVD moyenne sur les graines ;
- références classiques à budget de paramètres égal (`compare_classical.py`) : marginales, Chow-Liu, modèle autorégressif, MPS, RBM et table exacte si elle tient dans le budget ; règle des 10 %.

Durée mesurée avant le lancement : de 0,4 à 2,5 s par entraînement jusqu'à 8 qubits, environ 30 minutes estimées avec 10 processus. La durée réelle est dans le rapport.

## Les trois tests du conseiller

Réglage identique à celui de décembre (V0, 5 voisins, ordre « hybrid », ex aequo à 0,001 près). Chaque test compare V0 à la règle fixe (la configuration de meilleur rang moyen sur la base disponible).

| Test | Voisins disponibles | Question |
|---|---|---|
| `december_base` | Les 50 problèmes de décembre seulement | La base actuelle suffit-elle pour un genre de problème nouveau ? C'est la situation d'un client aujourd'hui. |
| `family_out` | Décembre + les problèmes métier des **autres** familles | Agrandir la base aide-t-il une famille qu'on n'a encore jamais vue ? |
| `combined_loo` | Toute la base sauf le problème testé | Une fois la famille dans la base (à d'autres tailles), la recommandation est-elle bonne ? On vérifie aussi que les 50 problèmes de décembre ne se dégradent pas. |

L'écart entre `december_base` et `combined_loo` mesure ce que rapporte la croissance de la base. C'est l'argument « la base prend de la valeur avec le temps », cette fois chiffré.

## Refaire la campagne

Depuis la racine du dépôt (PowerShell) :

```powershell
# 1. Mesure de durée (quelques configurations par taille), puis estimation
.venv\Scripts\python -X utf8 scripts\validate_recommender.py build --suite applied --qubits 4 5 6 7 8 --seeds 0 1 2 --grid data\campaign-2027-01\grid.csv --workers 10 --measure
# 2. Grille complète (on peut interrompre et relancer : ce qui est fait est sauté)
.venv\Scripts\python -X utf8 scripts\validate_recommender.py build --suite applied --qubits 4 5 6 7 8 --seeds 0 1 2 --grid data\campaign-2027-01\grid.csv --workers 10
# 3. Références classiques à budget égal
.venv\Scripts\python -X utf8 scripts\compare_classical.py --suite applied --grid data\campaign-2027-01\grid.csv --out data\campaign-2027-01\classical --workers 10
# 4. Tests du conseiller, tableaux par famille, rapport
.venv\Scripts\python -X utf8 scripts\analyze_campaign.py
```

Sorties dans `data/campaign-2027-01/` :

- `grid.csv` (une ligne par entraînement, même format que la base) et `build.log` ;
- `classical/` : `per_problem.csv`, `per_budget.csv`, `summary.json`, `table.md` ;
- `analysis/` : `report.md` (les tableaux), `summary.json`, `families.csv`, `recommender_per_problem.csv`.

## Incident du 18 décembre : plantages en parallèle

Les deux premiers lancements à 10 processus se sont arrêtés net (`BrokenProcessPool`). Le journal Windows montre une violation d'accès (code `c0000005`) dans un processus Python. Le même plantage s'est produit à 6 et 8 processus, alors que les entraînements, rejoués un par un, passaient tous.

La cause probable : chaque processus lance ses propres fils de calcul matriciel, et ils se gênent. La correction : **un seul fil par processus** (`OMP_NUM_THREADS`, `OPENBLAS_NUM_THREADS`, `MKL_NUM_THREADS`, `RAYON_NUM_THREADS` à 1). Elle est désormais en tête de `scripts/validate_recommender.py`, donc les commandes ci-dessus marchent telles quelles. Les 196 entraînements faits avant ou pendant le diagnostic sont valides et ont été gardés : le script les saute.

## Ce qu'il reste à faire après la campagne

- ~~Lire `analysis/report.md` et remplir la section « Résultats »~~ : fait le 19 décembre 2026.
- Décider si les 55 problèmes entrent dans la base livrée (`data/results_grid.csv`, importée au démarrage de l'API), et si la règle fixe et le conseiller doivent être recalibrés.
- Si une famille donne un avantage net au QCBM, en faire l'exemple d'entretien et une étude Go / No-Go d'exemple (`scripts/build_study.py`).
- Les versions sur **données réelles publiques** (rendements d'indices, courbes de charge publiées) restent à faire : il faudra vérifier la licence de chaque source avant de l'intégrer.

## Résultats

Campagne terminée le 19 décembre 2026 : **20 790 entraînements** (55 problèmes × 126 configurations × 3 graines), aucun manquant. Les tableaux complets sont dans `data/campaign-2027-01/analysis/report.md`, `classical/table.md` et `learned_ranker/table.md`.

### En une phrase pour un entretien

« Sur 55 problèmes métier de 4 à 8 qubits, un modèle classique de même taille fait mieux que le circuit quantique dans 53 cas. Les deux exceptions sont à 8 qubits, dont une sur des données qui viennent elles-mêmes d'un système quantique. Et notre conseiller dit "classique" dans ces 53 cas, ce qui est exactement son rôle. »

### 1. Quantique contre classique, à budget de paramètres égal

| Qubits | Problèmes | QCBM meilleur (> 10 %) | Équivalents | Classique meilleur |
|---|---|---|---|---|
| 4 à 7 | 44 | 0 | 0 | 44 |
| 8 | 11 | 1 | 1 | 9 |

- **Le QCBM gagne sur l'Ising quantique critique à 8 qubits** : TVD 0,049 (hardware_efficient, 2 couches, 32 paramètres) contre 0,162 pour la meilleure référence classique d'au plus autant de paramètres (machine de Boltzmann restreinte, 26 paramètres). C'est **le premier cas de toute notre base où le QCBM bat les références fortes**. Nuances à dire : un seul problème, une seule taille ; à 7 qubits, la même famille est gagnée par une machine de Boltzmann (0,0025 contre 0,039). C'est un signal à suivre, pas une preuve d'avantage.
- **Équivalence sur les défauts de crédit faiblement corrélés à 8 qubits** : TVD 0,056 (8 paramètres) contre 0,059 pour l'arbre de Chow-Liu.
- **Partout ailleurs, le classique gagne**, le plus souvent une machine de Boltzmann restreinte (31 problèmes) ou la table de probabilités exacte quand le circuit a au moins autant de paramètres qu'elle (22 problèmes).
- Contre les **références simples** (marginales indépendantes, Chow-Liu), le QCBM gagne sur 51 problèmes et fait jeu égal sur 4 : comparer le quantique à une référence faible donne une fausse impression de victoire. C'est l'argument central du produit, désormais vérifié sur des problèmes métier.

### 2. Le conseiller V0 sur un genre de problème nouveau

| Base disponible | Top-1 V0 | Top-1 règle | Top-6 V0 | Top-6 règle | Top-6 : gagnés / perdus contre la règle |
|---|---|---|---|---|---|
| Décembre seule (situation d'un client aujourd'hui) | 25 % | 25 % | 84 % | 84 % | 0 / 0 |
| Décembre + autres familles métier | 25 % | 25 % | 95 % | 87 % | 4 / 0 (p = 0,125) |
| Base complète (famille connue) | 25 % | 25 % | 95 % | 89 % | 3 / 0 (p = 0,25) |

- **Le premier choix chute sur ces problèmes** : 25 % contre 56 % en décembre, pour V0 comme pour la règle. Les problèmes métier sont plus durs à deviner. Le choix au hasard reste à 1 %.
- **Agrandir la base améliore la liste de 6** : 84 % → 95 %, et V0 passe devant la règle (87 %). La différence va dans le bon sens sur chaque problème discordant (4 contre 0), mais **elle n'est pas significative** (test de McNemar, p = 0,125). À dire comme une tendance.
- **La base de décembre ne se dégrade pas** avec les nouveaux problèmes : top-1 62 % (règle 62 %), top-6 86 % (règle 78 %).
- Par famille, le premier choix va de 0 % (charge de sinistres, Ising quantique, rendements calme / crise) à 60 % (charge électrique, deux actifs).

### 3. L'IA (modèle appris) bat-elle la règle fixe avec plus de données ?

Script `scripts/evaluate_learned_ranker.py` : même principe que V1 (prédire la qualité d'une configuration à partir du problème et du circuit), entraîné sur les deux grilles, chaque famille laissée de côté à tour de rôle. L'IA et la règle apprennent sur les mêmes problèmes. Protocole fixé avant de lire les résultats ; les deux modèles sont publiés.

| Test (top-1) | Règle fixe | Gradient boosting | Forêt aléatoire |
|---|---|---|---|
| 105 problèmes, famille laissée de côté | 41 % | 33 % (9 gagnés / 17 perdus, p = 0,17) | 40 % (9 / 10, p = 1) |
| Problèmes de janvier, entraînés sur décembre seul | 25 % | 24 % | 27 % |
| Problèmes de janvier, entraînés sur décembre + autres familles | 25 % | 16 % | 24 % |

**Réponse : non.** Avec deux fois plus de problèmes (105 au lieu de 50) et des familles très différentes, aucun modèle appris ne bat la règle fixe en premier choix. Ajouter des données n'aide pas l'IA à généraliser à une famille jamais vue (gradient boosting : 24 % → 16 %). En top-6, tout le monde est entre 76 et 92 %.

Ce qu'on en conclut : sur ce type de problème, le bon premier choix dépend surtout de la taille et peu de la forme des données. La valeur du produit reste la base mesurée, la liste courte et la comparaison honnête au classique, pas un modèle qui devinerait mieux qu'une règle. On le dit tel quel.

### 4. Durées

Durée médiane d'un entraînement : 1,3 s à 4 qubits, 5,7 s à 8 qubits. Le temps cumulé affiché dans `report.md` pour 6 et 7 qubits (118 h et 37 h) est **gonflé par la mise en veille du PC** pendant la nuit : 18 entraînements en cours ont compté 10 min à 14,7 h chacun (143 h au total). Hors ces 18, la campagne représente environ 33 h de calcul.

### 5. Suite : l'Ising quantique à 9 et 10 qubits

Lancé le 19 décembre 2026 pour vérifier si la victoire du QCBM à 8 qubits tient quand la taille augmente. Même protocole (126 configurations, graines 0, 1 et 2, 756 entraînements, 55 min avec 10 processus). C'est une **expérience de recherche hors du périmètre du produit** : la bibliothèque limite les distributions à 8 qubits, et `scripts/run_ising_large.py` (grille) et la variable `STOCHASTIQ_RESEARCH_MAX_QUBITS=10` (pour `compare_classical.py`) ne relèvent cette limite que dans leurs propres processus. Sorties dans `data/campaign-2027-01/ising-9-10/`.

**Au meilleur QCBM, le classique reprend la main** : à 9 qubits, TVD 0,058 (54 paramètres) contre 0,007 pour une machine de Boltzmann de 49 paramètres ; à 10 qubits, 0,061 (60 paramètres) contre 0,022 pour un modèle autorégressif de 55 paramètres.

**Mais à petit budget, l'écart se confirme et se répète** : en se limitant au circuit hardware_efficient à 2 couches (4 paramètres par qubit), le QCBM fait environ 3 fois mieux que la meilleure référence forte d'au plus autant de paramètres, à chaque taille à partir de 8 qubits.

| Qubits | QCBM, 2 couches (paramètres) | Meilleure référence forte, même budget | QCBM, meilleur toutes tailles | Classique au budget de ce QCBM |
|---|---|---|---|---|
| 6 | 0,036 (24) | 0,009 (autorégressif) | 0,020 (36) | 0,001 |
| 7 | 0,040 (28) | 0,013 (autorégressif) | 0,039 (42) | 0,003 |
| 8 | 0,049 (32) | 0,162 (Boltzmann) | 0,049 (32) | 0,162 |
| 9 | 0,061 (36) | 0,193 (Chow-Liu) | 0,058 (54) | 0,007 |
| 10 | 0,069 (40) | 0,212 (Chow-Liu) | 0,061 (60) | 0,022 |

Lecture honnête : les modèles classiques forts (autorégressif, Boltzmann) ont besoin d'un nombre de paramètres qui croît plus vite que le nombre de qubits ; à partir de 8 qubits, ils ne tiennent plus dans un budget d'environ 4 paramètres par qubit, que le QCBM exploite bien sur cette famille. C'est un **avantage de budget**, réel et reproductible sur trois tailles, pas un avantage quantique général : avec 50 % de paramètres en plus, le classique repasse devant, largement. Phrase d'entretien : « sur des données issues d'un système quantique, à budget de paramètres très serré, le circuit quantique gagne d'un facteur 3 à 8, 9 et 10 qubits ; dès qu'on desserre le budget, le classique reprend la main. C'est le genre de nuance que notre outil mesure. »

### Décisions à prendre

- ~~Intégrer les 55 problèmes dans la base livrée~~ : en cours le 19 décembre 2026 (voir ci-dessous).
- Faire de l'Ising quantique l'exemple d'entretien « avantage de budget », avec le tableau ci-dessus et ses nuances.
- Ne pas remplacer la règle fixe par l'IA : elle ne la bat pas, même avec plus de données.

### 6. Intégration dans la base livrée

`scripts/build_results.py --applied` entraîne les 55 problèmes métier avec le protocole de la base du moteur (7 ansatz × couches 1 à 4, KL/Adam, 200 itérations, graine 0, puis les trois profils de bruit en ligne) : 1 540 configurations, 6 160 lignes, dans `data/results.db` (copie de sauvegarde : `data/results.before-applied.db`). La grille de campagne ne pouvait pas être recopiée telle quelle : elle ne garde pas les paramètres appris, nécessaires aux évaluations sous bruit.

Incident : le premier lancement (6 processus) s'est figé après 52 configurations, processus inactifs, sans erreur. Arrêté puis relancé (le script reprend où il en était) ; la reprise n'a pas bloqué.
