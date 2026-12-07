# Validation du recommandeur (v0.4)

Cette page répond à deux questions. Quand le recommandeur V0 conseille une configuration (ansatz, couches, perte, optimiseur), est-elle proche de la meilleure ? Et combien de calcul évite-t-on par rapport à l'essai de toutes les configurations ?

**En bref.** Le premier conseil de V0 n'est pas meilleur que celui d'une règle fixe, ni sur les gaussiennes ni sur les distributions variées : 48 % de configurations optimales contre 56 %, pour un regret moyen égal. V0 est utile par son classement : en entraînant ses 6 premières propositions au lieu des 126, on trouve la meilleure configuration dans 84 % des cas et on évite 75 % des circuits.

Les chiffres datent du 7 décembre 2026. Ils sont produits par `scripts/validate_recommender.py` (bibliothèque 0.1.0). Les fichiers sont dans `data/validation/` :
- jeu complet : `grid.csv` (les 6 300 entraînements), `per_problem.csv`, `summary.json`, `table.md` et `figures/` ;
- sous-jeux : `gaussiennes/` et `variees/`.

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

| Indicateur | Recommandeur V0 | Règle fixe | Hasard |
|---|---|---|---|
| Top-1 | 48 % | 56 % | 5 % |
| Top-3 | 66 % | | |
| Quasi optimal (regret ≤ 0,01) | 68 % | | |
| Regret moyen en TVD (top-1) | 0,0118 | 0,0118 | 0,2912 |
| Regret médian / maximal en TVD | 0,0015 / 0,0843 | | |
| Regret moyen en TVD (meilleure des 3) | 0,0035 | | |
| Regret moyen en fidélité | 0,0053 | | |
| Entraînements évités | 98 % | | |
| Circuits évalués évités | 87 % | | |

| Qubits | Problèmes | Top-1 | Top-3 | Regret moyen V0 | Regret moyen règle fixe |
|---|---|---|---|---|---|
| 3 | 12 | 100 % | 100 % | 0,0000 | 0,0000 |
| 4 | 13 | 85 % | 100 % | 0,0018 | 0,0094 |
| 5 | 12 | 8 % | 50 % | 0,0092 | 0,0067 |
| 6 | 13 | 0 % | 15 % | 0,0350 | 0,0297 |

| Famille | Problèmes | Top-1 | Top-3 | Regret moyen V0 |
|---|---|---|---|---|
| Gaussiennes | 12 | 50 % | 75 % | 0,0111 |
| Mélanges de gaussiennes | 12 | 50 % | 67 % | 0,0073 |
| Log-normales | 8 | 50 % | 50 % | 0,0083 |
| Ising | 8 | 50 % | 75 % | 0,0141 |
| Bits indépendants | 4 | 50 % | 50 % | 0,0172 |
| Creuses aléatoires | 4 | 25 % | 75 % | 0,0292 |
| Bars-and-Stripes | 2 | 50 % | 50 % | 0,0011 |

**Courbe top-k.** Part des problèmes dont l'optimum est parmi les k premières propositions :

| k | 1 | 2 | 3 | 4 | 5 | 6 | 8 | 10 |
|---|---|---|---|---|---|---|---|---|
| Top-k | 48 % | 56 % | 66 % | 72 % | 76 % | 84 % | 90 % | 94 % |
| Circuits évités | 96 % | 91 % | 87 % | 83 % | 79 % | 75 % | 68 % | 63 % |
| Regret moyen | 0,0118 | 0,0051 | 0,0035 | 0,0030 | 0,0014 | 0,0005 | 0,0003 | 0,0001 |

**Sous-jeux, pris seuls.** Le recommandeur ne voit alors que les problèmes du même sous-jeu :

| Jeu | Top-1 V0 | Top-1 règle fixe | Top-3 V0 | Regret moyen V0 | Regret moyen règle fixe |
|---|---|---|---|---|---|
| Gaussiennes et mélanges (24) | 46 % | 46 % | 50 % | 0,0096 | 0,0105 |
| Distributions variées (26) | 50 % | 50 % | 62 % | 0,0177 | 0,0163 |

![Top-k](../data/validation/figures/topk.png)

![Regret par problème](../data/validation/figures/regret.png)

![Regret contre calcul évité](../data/validation/figures/compromis.png)

## Lecture

- **Des distributions plus variées ne suffisent pas.** L'hypothèse était que V0 battrait la règle fixe quand la meilleure configuration change d'une forme de distribution à l'autre. Ce n'est pas le cas : la meilleure configuration dépend surtout de la taille du problème, pas de sa forme. Adam gagne sur les 50 problèmes, 3 couches sur 43 ; data_reuploading et strongly_entangling se partagent 33 des 50 premières places. Une règle « 3 couches, KL, Adam, ansatz expressif » est donc déjà presque optimale.
- **V0 bat la règle là où il a des voisins proches.** À 4 qubits, son regret est 5 fois plus faible (0,0018 contre 0,0094). À 5 et 6 qubits, il fait un peu moins bien que la règle. Ses voisins sont alors plus loin, et les 6 problèmes jugés « données insuffisantes » sont tous à 6 qubits ou des Bars-and-Stripes.
- **Le classement, lui, apporte une vraie économie.** La règle fixe ne donne qu'une configuration. V0 en donne un ordre : 84 % d'optimum en 6 essais sur 126, avec 75 % de circuits évités et un regret moyen de 0,0005.
- **L'incertitude est informative.** Sa corrélation de rang avec le regret vaut 0,67 (Spearman). Sur les problèmes jugés fiables (88 %), le top-1 vaut 52 %.
- **Le QCBM bat nos références classiques.** En simulation, la meilleure configuration fait au moins 10 % mieux, en TVD, que la meilleure des deux références classiques (marginales indépendantes, arbre de Chow-Liu) sur 44 problèmes sur 50. Les 6 autres sont les 4 « bits indépendants », que les marginales représentent exactement, et 2 Ising. Ces références classiques sont simples : un modèle classique plus riche (réseau de neurones, machine de Boltzmann) n'a pas été comparé.

## Pistes

- **Recommandeur hybride.** Suivre V0 quand son plus proche voisin est proche et son incertitude basse ; sinon, suivre la règle fixe. À tester sur un jeu séparé, pour ne pas régler le seuil sur les données de validation.
- **Classer aussi par coût.** Parmi les configurations ex aequo, préférer la moins coûteuse. Aujourd'hui, V0 et la règle recommandent des configurations de coût voisin : 16 100 contre 16 500 circuits par entraînement en moyenne.
- **Plusieurs graines**, des distributions plus grandes (7-8 qubits) et des données de vraies machines.

## Limites

- **Une seule graine par configuration** : un écart entre deux configurations proches peut tenir à l'initialisation. `build --seeds 0 1 2` triple la durée.
- **Simulation exacte seulement** : ni bruit ni machine. V1 (modèle de prédiction, KL/Adam seulement) n'est pas validé par ce protocole.
- **Références classiques simples** (voir Lecture).
- **Durée non mesurée de façon fiable** : le poste s'est mis en veille pendant le premier calcul. L'estimation du script utilise désormais la médiane des durées, qui résiste à ces mises en veille.

## Reproduire

```powershell
.venv\Scripts\python scripts\validate_recommender.py build --suite all --measure      # estimation (arrêt au-delà de 2 h sans --yes)
.venv\Scripts\python scripts\validate_recommender.py build --suite all --workers 8    # reprise possible
.venv\Scripts\python scripts\validate_recommender.py evaluate --suite all --k 3
.venv\Scripts\python scripts\validate_recommender.py evaluate --suite gaussian --out data\validation\gaussiennes
.venv\Scripts\python scripts\validate_recommender.py evaluate --suite diverse --out data\validation\variees
```

L'API sert la synthèse du jeu complet (`GET /projects/{id}/recommend/validation`, réglage `VALIDATION_SUMMARY`). Le rapport imprimable du conseil l'affiche dans sa section « Validation » quand le moteur est V0.
