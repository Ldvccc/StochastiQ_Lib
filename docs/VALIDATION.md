# Validation du recommandeur (v0.4)

Cette page répond à une question : quand le recommandeur V0 conseille une configuration (ansatz, couches, perte, optimiseur), à quel point est-elle proche de la meilleure ? Et combien de calcul évite-t-on par rapport à l'essai de toutes les configurations ?

Chiffres du 7 décembre 2026, produits par `scripts/validate_recommender.py` (bibliothèque 0.1.0). Fichiers dans `data/validation/` : `grid.csv`, `per_problem.csv`, `summary.json`, `table.md`, `figures/`.

## Protocole

- **Distributions** (`ml/validation.py`, `validation_problems`) : 24 problèmes, 6 par nombre de qubits, de 3 à 6 qubits.
  - Trois gaussiennes : centrée (écart-type 2^n/6), étroite et décentrée (moyenne 2^n/3, écart-type 2^n/12), large (écart-type 2^n/3).
  - Trois mélanges (`gaussian_mixture`) : 2 composantes, 3 composantes, 2 composantes asymétriques (poids 0,7 et 0,3, écarts-types différents).
- **Espace de recherche** : 7 ansatz du catalogue × 1 à 3 couches × pertes KL et MMD × optimiseurs Adam, SPSA et COBYLA, soit 126 configurations.
- **Vérité terrain** : recherche exhaustive. Les 126 configurations sont entraînées sur chacun des 24 problèmes (3 024 entraînements), en simulation exacte, 200 itérations, pas 0,1, graine 0. La meilleure configuration est celle de TVD la plus basse.
- **Leave-one-out** : pour chaque problème, le recommandeur V0 (5 voisins) ne voit que les 23 autres. Son classement est comparé à la vérité terrain du problème.
- **Ex aequo** : deux configurations à moins de 0,001 de TVD l'une de l'autre sont tenues pour ex aequo (`--tie`). *Choix de ma part* : à 3 qubits, 15 à 23 configurations atteignent une TVD de l'ordre de 1e-6, et la « meilleure » au sens strict ne serait départagée que par le bruit numérique.
- **Références** :
  - règle fixe : toujours la configuration de meilleur rang moyen sur les 23 autres problèmes. Ici, c'est strongly_entangling ou data_reuploading, 3 couches, KL/Adam ;
  - hasard : espérance d'un tirage uniforme parmi les 126 configurations.

## Indicateurs

| Indicateur | Définition |
|---|---|
| Top-1 | la configuration recommandée est optimale (à 0,001 près) |
| Top-k | une configuration optimale est parmi les k premières recommandées |
| Quasi optimal | regret de la recommandée ≤ 0,01 en TVD |
| Regret | TVD de la recommandée − meilleure TVD ; regret en fidélité : meilleure fidélité − fidélité de la recommandée |
| Regret top-k | on entraîne les k premières et on garde la meilleure |
| Entraînements évités | 1 − k / 126 |
| Circuits évités | 1 − circuits des k entraînements / circuits des 126 (Adam : 2 × paramètres + 1 circuits par itération ; SPSA : 3 ; COBYLA : 1) |

## Résultats (k = 3)

| Indicateur | Recommandeur V0 | Règle fixe | Hasard |
|---|---|---|---|
| Top-1 | 46 % | 46 % | 5 % |
| Top-3 | 50 % | | |
| Quasi optimal (regret ≤ 0,01) | 71 % | | |
| Regret moyen en TVD (top-1) | 0,0096 | 0,0105 | 0,2303 |
| Regret médian / maximal en TVD | 0,0017 / 0,0594 | | |
| Regret moyen en TVD (meilleure des 3) | 0,0053 | | |
| Regret moyen en fidélité | 0,0029 | | |
| Entraînements évités | 98 % | | |
| Circuits évalués évités | 87 % | | |

| Qubits | Top-1 | Top-3 | Regret moyen V0 | Regret moyen règle fixe |
|---|---|---|---|---|
| 3 | 100 % | 100 % | 0,0000 | 0,0000 |
| 4 | 83 % | 83 % | 0,0004 | 0,0005 |
| 5 | 0 % | 17 % | 0,0090 | 0,0114 |
| 6 | 0 % | 0 % | 0,0292 | 0,0302 |

| Famille | Top-1 | Top-3 | Regret moyen V0 |
|---|---|---|---|
| Gaussiennes (12) | 42 % | 42 % | 0,0132 |
| Mélanges de gaussiennes (12) | 50 % | 58 % | 0,0061 |

Le recommandeur juge 92 % de ses recommandations fiables. Les 2 problèmes signalés « données insuffisantes » sont des gaussiennes à 3 qubits, écartées parce que leur plus proche voisin est au-delà de 2 écarts-types (bord de l'espace des descripteurs) et non pour leur incertitude ; elles sont pourtant bien recommandées. L'incertitude du kNN reste informative : sa corrélation de rang avec le regret vaut 0,80 (Spearman). Le seuil de 0,05 est simplement trop large pour ces regrets, qui ne dépassent pas 0,06 : un seuil plus bas ferait mieux le tri. *Supposition non testée, à régler sur une base plus grande.*

Courbe top-k : 46 % (k = 1), 50 % (3), 67 % (5), 83 % (6), 92 % (8), 96 % (9 et 10). Avec k = 6, il reste 74 % des circuits évités et le regret moyen tombe à 0,0007.

![Top-k](../data/validation/figures/topk.png)

![Regret par problème](../data/validation/figures/regret.png)

![Regret contre calcul évité](../data/validation/figures/compromis.png)

## Lecture

- **Le classement compte plus que le premier choix.** En top-1, V0 ne fait pas mieux que la règle fixe (46 % contre 46 %, regret 0,0096 contre 0,0105). Sur ce jeu, les distributions se ressemblent trop pour que les voisins apportent plus que « 3 couches, KL, Adam, ansatz expressif ». L'apport de V0 est son classement : en entraînant ses 6 premières configurations au lieu des 126, on trouve l'optimum dans 83 % des cas en évitant 74 % des circuits.
- **Adam domine.** La meilleure configuration utilise Adam sur les 24 problèmes, 3 couches sur 21. SPSA, à 200 itérations, n'est jamais compétitif. La perte KL l'emporte sur 15 problèmes, MMD sur 9.
- **De 5 à 6 qubits, personne ne trouve l'optimum exact.** Seules 1 ou 2 configurations sont à 0,001 de la meilleure, et le regret de V0 monte à 0,03 en moyenne à 6 qubits, avec un maximum de 0,06 sur la gaussienne large à 6 qubits.
- **Le hasard est très loin** (regret 0,23) : choisir une configuration au hasard est une mauvaise idée, alors que n'importe quelle règle raisonnable fait déjà bien.

## Limites

- Une seule graine par configuration. L'écart entre deux configurations ex aequo peut tenir à l'initialisation ; plusieurs graines se demandent avec `build --seeds 0 1 2`, ce qui triple la durée.
- 24 problèmes d'une même famille élargie (gaussiennes et mélanges). Le problème exclu garde des voisins très proches dans la base, par exemple la même forme à un autre nombre de qubits. La généralisation à des distributions vraiment différentes (Bars-and-Stripes, Ising) n'est pas mesurée ici.
- Simulation exacte seulement : ni bruit ni machine. V1 (modèle de prédiction, KL/Adam seulement) n'est pas validé par ce protocole.
- Durée : l'estimation préalable annonçait 19 minutes sur 4 processus. La durée réelle n'a pas été mesurée de façon fiable, parce que le poste s'est mis en veille pendant le calcul et que le script mesure le temps à l'horloge murale.

## Reproduire

```powershell
.venv\Scripts\python scripts\validate_recommender.py build --measure      # estimation (arrêt au-delà de 2 h sans --yes)
.venv\Scripts\python scripts\validate_recommender.py build --workers 8    # reprise possible
.venv\Scripts\python scripts\validate_recommender.py evaluate --k 3
```

L'API sert la synthèse (`GET /projects/{id}/recommend/validation`, réglage `VALIDATION_SUMMARY`). Le rapport imprimable du conseil l'affiche dans sa section « Validation » quand le moteur est V0.
