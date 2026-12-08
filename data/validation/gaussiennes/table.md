| Indicateur | Recommandeur V0 (ordre « hybrid ») | Règle fixe | Hasard |
|---|---|---|---|
| Top-1 (configuration optimale, à 0,001 près) | 46 % | 46 % | 5 % |
| Top-3 | 71 % | 75 % | |
| Quasi optimal (regret ≤ 0,01) | 62 % | | |
| Regret moyen en TVD (top-1) | 0,0105 | 0,0105 | 0,2303 |
| Regret médian / maximal en TVD | 0,0025 / 0,0676 | | |
| Regret moyen en TVD (meilleure des 3) | 0,0023 | 0,0034 | |
| Regret moyen en fidélité | 0,0022 | | |
| Entraînements évités (top-3 au lieu de l'exhaustif) | 98 % | | |
| Circuits évalués évités | 87 % | | |

Recommandations jugées fiables (incertitude sous le seuil) : 92 % des problèmes ; top-1 41 %, regret moyen 0,0115.

| Qubits | Problèmes | Top-1 | Top-3 | Regret moyen V0 | Regret moyen règle fixe |
|---|---|---|---|---|---|
| 3 | 6 | 100 % | 100 % | 0,0000 | 0,0000 |
| 4 | 6 | 83 % | 100 % | 0,0005 | 0,0005 |
| 5 | 6 | 0 % | 67 % | 0,0114 | 0,0114 |
| 6 | 6 | 0 % | 17 % | 0,0302 | 0,0302 |

| Famille | Problèmes | Top-1 | Top-3 | Regret moyen V0 |
|---|---|---|---|---|
| gaussiennes | 12 | 42 % | 67 % | 0,0121 |
| mélanges de gaussiennes | 12 | 50 % | 75 % | 0,0089 |
