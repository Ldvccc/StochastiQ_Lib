| Indicateur | Recommandeur V0 | Règle fixe | Hasard |
|---|---|---|---|
| Top-1 (configuration optimale, à 0,001 près) | 46 % | 46 % | 5 % |
| Top-3 | 50 % | | |
| Quasi optimal (regret ≤ 0,01) | 71 % | | |
| Regret moyen en TVD (top-1) | 0,0096 | 0,0105 | 0,2303 |
| Regret médian / maximal en TVD | 0,0017 / 0,0594 | | |
| Regret moyen en TVD (meilleure des 3) | 0,0053 | | |
| Regret moyen en fidélité | 0,0029 | | |
| Entraînements évités (top-3 au lieu de l'exhaustif) | 98 % | | |
| Circuits évalués évités | 87 % | | |

Recommandations jugées fiables (incertitude sous le seuil) : 92 % des problèmes ; top-1 41 %, regret moyen 0,0105.

| Qubits | Problèmes | Top-1 | Top-3 | Regret moyen V0 | Regret moyen règle fixe |
|---|---|---|---|---|---|
| 3 | 6 | 100 % | 100 % | 0,0000 | 0,0000 |
| 4 | 6 | 83 % | 83 % | 0,0004 | 0,0005 |
| 5 | 6 | 0 % | 17 % | 0,0090 | 0,0114 |
| 6 | 6 | 0 % | 0 % | 0,0292 | 0,0302 |

| Famille | Problèmes | Top-1 | Top-3 | Regret moyen V0 |
|---|---|---|---|---|
| gaussiennes | 12 | 42 % | 42 % | 0,0132 |
| mélanges de gaussiennes | 12 | 50 % | 58 % | 0,0061 |
