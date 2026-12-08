# Validation du recommandeur (v0.4)

Cette page répond à deux questions. Quand le recommandeur V0 conseille une configuration (ansatz, couches, perte, optimiseur), est-elle proche de la meilleure ? Et combien de calcul évite-t-on par rapport à l'essai de toutes les configurations ?

**En bref.** Le premier recommandeur V0 (plus proches voisins) faisait moins bien qu'une règle fixe en premier choix : 48 % de configurations optimales contre 56 %. Nous avons testé une douzaine d'autres ordres, avec des réglages choisis par leave-one-out imbriqué, ainsi que le modèle de prédiction V1. **Aucun ne bat la règle de façon significative.** V0 propose donc désormais en premier la configuration de meilleur rang moyen sur toute la base, qui est la règle apprise sur les données : 56 % en premier choix, à égalité avec la règle. Viennent ensuite, en alternance, la meilleure à même taille et la suivante au rang moyen. En entraînant ses 6 premières propositions au lieu des 126, on trouve la meilleure configuration dans 88 % des cas et on évite 75 % des circuits. Le classement de la règle fait aussi bien : la valeur tient à la base de benchmarks et au protocole, pas à un modèle.

Les chiffres datent du 7 décembre 2026. Ils sont produits par `scripts/validate_recommender.py` (bibliothèque 0.2.0). Les fichiers sont dans `data/validation/` :
- jeu complet, ordre hybride (par défaut) : `grid.csv` (les 6 300 entraînements), `per_problem.csv`, `summary.json`, `table.md` et `figures/` ;
- jeu complet, ordre d'origine des plus proches voisins : `v0-knn/` ;
- sous-jeux, ordre hybride : `gaussiennes/` et `variees/`.

## Protocole

### Distributions

`ml/validation.py`, `validation_problems` : 50 problèmes de 3 à 6 qubits.

| Jeu | Problèmes | Contenu |
|---|---|---|
| `gaussian` | 24 | Par nombre de qubits : 3 gaussiennes (centrée, étroite et décentrée, large) et 3 mélanges (`gaussian_mixture` : 2 composantes, 3 composantes, 2 composantes asymétriques). |
| `diverse` | 26 | Log-normales (σ = 0,5 et 1), Ising faiblement (β = 0,5) et fortement (β = 2) corrélé, bits indépendants, distribution creuse aléatoire (Dirichlet α = 0,3), Bars-and-Stripes à 4 et 6 qubits. |
| `all` | 50 | Les deux. C'est le jeu de référence. |

### Espace de recherche et vérité terrain

- **Espace de recherche** : 7 ansatz du catalogue × 1 à 3 couches × pertes KL et MMD × optimiseurs Adam, SPSA et COBYLA, soit 126 configurations.
- **Vérité terrain, par recherche exhaustive** : les 126 configurations sont entraînées sur chaque problème, en simulation exacte, avec 200 itérations, un pas de 0,1 et la graine 0. La meilleure configuration est celle de TVD la plus basse.
- **Ex aequo** : deux configurations à moins de 0,001 de TVD l'une de l'autre sont considérées comme ex aequo. *Choix de ma part* : à 3 qubits, des dizaines de configurations atteignent une TVD de l'ordre de 1e-6. Une meilleure au sens strict n'y serait que du bruit numérique.

### Leave-one-out et références

- **Leave-one-out** : pour chaque problème, le recommandeur V0 (5 voisins) ne voit que les autres problèmes du jeu, puis on compare son classement à la vérité terrain.
- **Règle fixe** : toujours la configuration de meilleur rang moyen sur les autres problèmes. Sur le jeu complet, c'est toujours data_reuploading, 3 couches, KL/Adam.
- **Hasard** : espérance d'un tirage uniforme parmi les 126 configurations.

## Indicateurs

| Indicateur | Définition |
|---|---|
| Top-1 | la configuration recommandée est optimale (à 0,001 près) |
| Top-k | une configuration optimale est parmi les k premières recommandées |
| Quasi optimal | regret de la recommandée ≤ 0,01 en TVD |
| Regret | TVD de la recommandée − meilleure TVD ; en fidélité : meilleure fidélité − fidélité de la recommandée |
| Regret top-k | regret quand on entraîne les k premières et qu'on garde la meilleure |
| Entraînements évités | 1 − k / 126 |
| Circuits évités | 1 − circuits des k entraînements / circuits des 126 (Adam : 2 × paramètres + 1 circuits par itération ; SPSA : 3 ; COBYLA : 1) |

## Résultats sur les 50 problèmes (k = 3)

| Indicateur | V0, ordre hybride | V0, ordre d'origine (knn) | Règle fixe | Hasard |
|---|---|---|---|---|
| Top-1 | 56 % | 48 % | 56 % | 5 % |
| Top-3 | 72 % | 66 % | 74 % | |
| Quasi optimal (regret ≤ 0,01) | 72 % | 68 % | | |
| Regret moyen en TVD (top-1) | 0,0118 | 0,0118 | 0,0118 | 0,2912 |
| Regret médian / maximal en TVD | 0,0001 / 0,1021 | 0,0015 / 0,0843 | | |
| Regret moyen en TVD (meilleure des 3) | 0,0025 | 0,0035 | 0,0035 | |
| Regret moyen en fidélité | 0,0027 | 0,0053 | | |
| Entraînements évités | 98 % | 98 % | | |
| Circuits évalués évités | 87 % | 87 % | | |

Recommandations jugées fiables (incertitude sous le seuil) : 92 % des problèmes ; leur top-1 vaut 59 %.

| Qubits | Problèmes | Top-1 hybride | Top-3 hybride | Regret hybride (= règle) | Regret knn |
|---|---|---|---|---|---|
| 3 | 12 | 100 % | 100 % | 0,0000 | 0,0000 |
| 4 | 13 | 85 % | 100 % | 0,0094 | 0,0018 |
| 5 | 12 | 25 % | 58 % | 0,0067 | 0,0092 |
| 6 | 13 | 15 % | 31 % | 0,0297 | 0,0350 |

| Famille | Problèmes | Top-1 | Top-3 | Regret moyen |
|---|---|---|---|---|
| Gaussiennes | 12 | 58 % | 67 % | 0,0074 |
| Mélanges de gaussiennes | 12 | 67 % | 75 % | 0,0063 |
| Log-normales | 8 | 38 % | 62 % | 0,0284 |
| Ising | 8 | 62 % | 75 % | 0,0047 |
| Bits indépendants | 4 | 50 % | 50 % | 0,0089 |
| Creuses aléatoires | 4 | 50 % | 100 % | 0,0083 |
| Bars-and-Stripes | 2 | 50 % | 100 % | 0,0456 |

**Courbe top-k.** Part des problèmes dont l'optimum est parmi les k premières propositions :

| k | 1 | 2 | 3 | 4 | 5 | 6 | 8 | 10 |
|---|---|---|---|---|---|---|---|---|
| V0 hybride | 56 % | 62 % | 72 % | 76 % | 86 % | 88 % | 92 % | 94 % |
| V0 knn (d'origine) | 48 % | 56 % | 66 % | 72 % | 76 % | 84 % | 90 % | 94 % |
| Règle fixe (son classement) | 56 % | 70 % | 74 % | 78 % | 80 % | 88 % | 92 % | 94 % |
| Circuits évités | 96 % | 91 % | 87 % | 83 % | 79 % | 75 % | 67 % | 63 % |
| Regret moyen, hybride | 0,0118 | 0,0041 | 0,0025 | 0,0016 | 0,0007 | 0,0004 | 0,0001 | 0,0001 |

**Sous-jeux, pris seuls** (ordre hybride). Le recommandeur ne voit alors que les problèmes du même sous-jeu :

| Jeu | Top-1 V0 | Top-1 règle | Top-3 V0 | Top-3 règle | Regret meilleure des 3, V0 | Idem, règle |
|---|---|---|---|---|---|---|
| Gaussiennes et mélanges (24) | 46 % | 46 % | 71 % | 75 % | 0,0023 | 0,0034 |
| Distributions variées (26) | 50 % | 50 % | 77 % | 73 % | 0,0066 | 0,0038 |

![Top-k](../data/validation/figures/topk.png)

![Regret par problème](../data/validation/figures/regret.png)

![Regret contre calcul évité](../data/validation/figures/compromis.png)

## Ordre des propositions (décembre 2026)

Le premier V0 classait les configurations par la TVD moyenne de ses 5 plus proches voisins. Il perdait contre la règle fixe en premier choix (48 % contre 56 %). Deux causes probables :
- une moyenne de TVD brutes est dominée par les voisins difficiles, où les TVD sont grandes ;
- 5 voisins donnent une estimation bruitée, alors que la règle s'appuie sur 49 problèmes.

`scripts/explore_rankings.py` compare, sur la même grille et sans nouvel entraînement, les ordres suivants. Les paramètres sont réglés par **leave-one-out imbriqué** : pour chaque problème tenu à l'écart, le réglage est choisi sur les 49 autres seulement.

| Ordre | Top-1 | Top-3 | Top-6 | Regret moyen | Δ regret / règle (IC 95 %) | Gagne / perd |
|---|---|---|---|---|---|---|
| Règle fixe (rang moyen global) | 56 % | 74 % | 88 % | 0,0118 | | |
| Règle, fréquence d'optimalité | 60 % | 74 % | 88 % | 0,0122 | +0,0005 [−0,0076 ; +0,0085] | 10 / 15 |
| Règle par taille, rang | 46 % | 68 % | 82 % | 0,0158 | +0,0040 [+0,0003 ; +0,0089] | 1 / 7 |
| Règle par taille, regret normalisé | 48 % | 72 % | 84 % | 0,0078 | −0,0040 [−0,0116 ; +0,0025] | 9 / 14 |
| Règle par taille, regret brut | 48 % | 72 % | 82 % | 0,0097 | −0,0021 [−0,0088 ; +0,0036] | 8 / 15 |
| V0 d'origine (5 voisins, TVD) | 48 % | 66 % | 84 % | 0,0118 | +0,0000 [−0,0081 ; +0,0079] | 8 / 15 |
| Noyau gaussien sur les descripteurs, rang (largeur imbriquée) | 54 % | 72 % | 88 % | 0,0154 | +0,0037 [+0,0000 ; +0,0094] | 0 / 2 |
| Idem, poids du nombre de qubits imbriqué | 52 % | 70 % | 88 % | 0,0183 | +0,0065 [+0,0012 ; +0,0134] | 0 / 4 |
| Noyau, regret normalisé, largeur et poids imbriqués | 50 % | 72 % | 88 % | 0,0106 | −0,0012 [−0,0088 ; +0,0057] | 8 / 13 |
| Même taille rétrécie vers la règle (λ imbriqué) | 56 % | 72 % | 88 % | 0,0129 | +0,0012 [+0,0000 ; +0,0035] | 0 / 1 |

« Gagne / perd » compte les problèmes où le regret diffère de plus de 0,001 de celui de la règle. Le réglage imbriqué revient presque toujours à la règle : largeur de noyau infinie dans 48 cas sur 50, rétrécissement total dans 43 cas sur 50. L'information locale (voisins, taille) n'améliore pas le premier choix de façon mesurable sur ces 50 problèmes. La meilleure variante, la règle par taille avec le regret normalisé, réduit le regret moyen d'un tiers, mais son intervalle contient zéro et elle perd sur plus de problèmes qu'elle n'en gagne.

**V1 comme recommandeur** (`scripts/evaluate_v1_recommender.py`, sous-espace KL/Adam, 21 configurations). V1 a été entraîné sur une grille qui contient les gaussiennes, log-normales, Ising et Bars-and-Stripes : seuls les 20 problèmes de familles qu'il n'a jamais vues donnent un résultat sans biais.

| Problèmes | Top-1 V1 | Top-1 règle | Top-3 V1 | Top-3 règle | Regret V1 | Regret règle |
|---|---|---|---|---|---|---|
| Familles jamais vues (20) | 55 % | 70 % | 90 % | 85 % | 0,0335 | 0,0049 |
| Familles vues, biaisé (30) | 57 % | 57 % | 87 % | 80 % | 0,0163 | 0,0131 |

V1 ne bat pas non plus la règle en premier choix. Son erreur de prédiction de la TVD (0,058 en moyenne sur les familles jamais vues) dépasse les écarts entre les meilleures configurations.

**Décision.** L'ordre « hybrid » devient l'ordre par défaut de V0 :
- en tête, la configuration de meilleur rang moyen sur la base ;
- ensuite, en alternance, la meilleure à même taille (regret normalisé) et la suivante au rang moyen.

Il garantit le premier choix de la règle et ajoute la variante la plus prometteuse pour la suite du classement. Au-delà du premier choix, son gain sur le classement de la règle n'est pas démontré :
- il est meilleur en top-5 (86 % contre 80 %) et en regret de la meilleure des 3 (0,0025 contre 0,0035) ;
- il est moins bon en top-2 (62 % contre 70 %) et sur le sous-jeu des distributions variées.

Ce choix a un prix : à 4 qubits, l'ordre des voisins avait un regret 5 fois plus faible (0,0018 contre 0,0094). L'ordre d'origine reste disponible (`KnnRecommender(frame, ranking="knn")`, `evaluate --ranking knn`).

## Lecture

- **La meilleure configuration dépend surtout de la taille du problème, pas de sa forme.** Adam gagne sur les 50 problèmes, 3 couches sur 43 ; data_reuploading et strongly_entangling se partagent 33 des 50 premières places. Une règle « 3 couches, KL, Adam, ansatz expressif » est donc déjà presque optimale, et aucun des ordres testés ne fait mieux de façon mesurable.
- **Le classement apporte une vraie économie, mais la règle aussi.** En 6 essais sur 126, l'optimum est trouvé dans 88 % des cas, avec 75 % de circuits évités et un regret moyen de 0,0004. Le classement de la règle donne le même 88 %. Ce qui a de la valeur aujourd'hui, c'est la base de benchmarks et le protocole qui produisent ce classement, pas l'algorithme qui l'ordonne.
- **Ce qui ferait gagner un moteur sur la règle** : des problèmes dont la meilleure configuration diffère vraiment, c'est-à-dire des données de clients, des tailles de 7 qubits et plus, des machines bruitées et plusieurs graines. Le protocole est prêt à le mesurer dès que la base les contiendra.
- **L'incertitude est informative.** Sur les problèmes jugés fiables (92 %), le top-1 vaut 59 %, contre 56 % sur l'ensemble.
- **Face à des modèles classiques de même taille, le QCBM perd presque toujours** (voir « Quantique contre classique »). La configuration à recommander compte donc moins que la question de savoir s'il faut un QCBM : sur ces problèmes, la réponse est non.

## Pistes

- **Plusieurs graines** : avec une seule graine, l'« optimum » d'un problème peut tenir à l'initialisation, et une partie des écarts entre ordres est du bruit.
- **Des problèmes plus grands et plus variés** (7 et 8 qubits, données de clients, machines bruitées), sur lesquels refaire `explore_rankings.py` avant de changer l'ordre par défaut.
- **Classer aussi par coût** : parmi les configurations ex aequo, préférer la moins coûteuse.
- **Chercher le régime où le QCBM a une chance** : bien moins de paramètres que les modèles classiques qui ajustent les données, donc plus de qubits, et un apprentissage à partir d'échantillons plutôt que de la distribution exacte.

## Quantique contre classique, à budget de paramètres égal (décembre 2026)

Jusqu'ici, ce document affirmait que la meilleure configuration QCBM battait « nos références classiques » sur 44 problèmes sur 50. Deux corrections :
- **le décompte était faux** : la grille donne 46 problèmes sur 50 ;
- **ces références étaient trop faibles** (marginales, n paramètres ; Chow-Liu, 2n − 1) face à des circuits de 9 à 54 paramètres.

Une QCBM de data_reuploading à 3 couches a 9n paramètres : à 3, 4 et 5 qubits, c'est plus que la table complète des probabilités (2^n − 1), qui reproduit la cible exactement.

`scripts/compare_classical.py` ajuste, pour chaque problème et chaque taille de circuit, les références fortes d'au plus autant de paramètres que le circuit (`docs/METRIQUES.md`, « Références classiques ») : modèle autorégressif, MPS, RBM et, si elle tient, la table exacte. Règle des 10 %.

| Meilleure QCBM du problème, comparée à… | QCBM meilleure | Équivalentes | Classique meilleur |
|---|---|---|---|
| références simples (marginales, Chow-Liu) | 46 | 0 | 4 |
| références fortes, même budget de paramètres | **1** | 0 | **49** |

- **33 problèmes sur 50** : la meilleure QCBM a au moins autant de paramètres que la table exacte, qui l'emporte donc trivialement.
- **Les 17 autres** : le classique gagne 16 fois, presque toujours la RBM. La TVD de la meilleure référence y vaut, en médiane, 7 % de celle de la QCBM, soit environ 14 fois mieux.
- **La seule victoire de la QCBM** (mélange à 3 composantes, 5 qubits, 30 paramètres : 0,0084 contre 0,0416 pour la RBM à 29 paramètres) tient probablement à un minimum local de la RBM : c'est le seul problème où elle fait moins bien que sur ses voisins.
- **Toutes les configurations** (6 300 entraînements, chacune comparée aux références de sa taille) : la QCBM gagne 81 fois, fait jeu égal 65 fois et perd 6 154 fois.

Par nombre de qubits, la QCBM gagne 0 fois sur 12 à 3 qubits, 0 sur 13 à 4, 1 sur 12 à 5 et 0 sur 13 à 6. Les fichiers sont dans `data/validation/classical/` (`per_problem.csv`, `per_budget.csv`, `summary.json`, `table.md`).

**Lecture.** À 3-6 qubits et sur la distribution exacte, il n'existe pas de régime où une QCBM simulée bat un modèle classique de même taille. Ce n'est pas une surprise théorique : un MPS de liaison 2^⌊n/2⌋ représente exactement tout état d'un circuit de n qubits, et à ces tailles il reste petit. Ce résultat déplace la valeur de l'outil : il ne sert pas à choisir le meilleur ansatz, il sert à **dire, chiffres à l'appui, que le quantique ne vaut pas le coup**, et à le redire quand la taille ou les données changent.

## Limites

- **Une seule graine par configuration** : un écart entre deux configurations proches peut tenir à l'initialisation. `build --seeds 0 1 2` triple la durée.
- **Simulation exacte seulement** : ni bruit ni machine. V1 (modèle de prédiction, KL/Adam seulement) n'est évalué que sur le sous-espace KL/Adam, et sans biais seulement sur 20 problèmes.
- **50 problèmes** : un écart de 4 points de top-1 correspond à 2 problèmes. Les comparaisons entre ordres sont données avec leur intervalle de confiance.
- **Références classiques simples** (voir Lecture).
- **Durée non mesurée de façon fiable** : le poste s'est mis en veille pendant le premier calcul. L'estimation du script utilise désormais la médiane des durées, qui résiste à ces mises en veille.

## Reproduire

```powershell
.venv\Scripts\python scripts\validate_recommender.py build --suite all --measure      # estimation (arrêt au-delà de 2 h sans --yes)
.venv\Scripts\python scripts\validate_recommender.py build --suite all --workers 8    # reprise possible
.venv\Scripts\python scripts\validate_recommender.py evaluate --suite all --k 3
.venv\Scripts\python scripts\validate_recommender.py evaluate --suite gaussian --out data\validation\gaussiennes
.venv\Scripts\python scripts\validate_recommender.py evaluate --suite diverse --out data\validation\variees
.venv\Scripts\python scripts\validate_recommender.py evaluate --suite all --ranking knn --out data\validation\v0-knn
.venv\Scripts\python -X utf8 scripts\explore_rankings.py                 # ordres comparés, réglages imbriqués (environ 30 s)
.venv\Scripts\python -X utf8 scripts\evaluate_v1_recommender.py          # V1 face à la règle (demande api\models)
.venv\Scripts\python -X utf8 scripts\compare_classical.py --workers 8    # QCBM contre références fortes (quelques minutes)
```

L'API sert la synthèse du jeu complet (`GET /projects/{id}/recommend/validation`, réglage `VALIDATION_SUMMARY`). Le rapport imprimable du conseil l'affiche dans sa section « Validation » quand le moteur est V0. Le site recopie ces fichiers dans `site/data/validation/`.
