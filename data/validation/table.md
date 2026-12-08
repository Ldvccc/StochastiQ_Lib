| Indicateur | Recommandeur V0 (ordre « hybrid ») | Règle fixe | Hasard |
|---|---|---|---|
| Top-1 (configuration optimale, à 0,001 près) | 56 % | 56 % | 5 % |
| Top-3 | 72 % | 74 % | |
| Quasi optimal (regret ≤ 0,01) | 72 % | | |
| Regret moyen en TVD (top-1) | 0,0118 | 0,0118 | 0,2912 |
| Regret médian / maximal en TVD | 0,0001 / 0,1021 | | |
| Regret moyen en TVD (meilleure des 3) | 0,0025 | 0,0035 | |
| Regret moyen en fidélité | 0,0027 | | |
| Entraînements évités (top-3 au lieu de l'exhaustif) | 98 % | | |
| Circuits évalués évités | 87 % | | |

Recommandations jugées fiables (incertitude sous le seuil) : 92 % des problèmes ; top-1 59 %, regret moyen 0,0088.

| Qubits | Problèmes | Top-1 | Top-3 | Regret moyen V0 | Regret moyen règle fixe |
|---|---|---|---|---|---|
| 3 | 12 | 100 % | 100 % | 0,0000 | 0,0000 |
| 4 | 13 | 85 % | 100 % | 0,0094 | 0,0094 |
| 5 | 12 | 25 % | 58 % | 0,0067 | 0,0067 |
| 6 | 13 | 15 % | 31 % | 0,0297 | 0,0297 |

| Famille | Problèmes | Top-1 | Top-3 | Regret moyen V0 |
|---|---|---|---|---|
| Bars-and-Stripes | 2 | 50 % | 100 % | 0,0456 |
| gaussiennes | 12 | 58 % | 67 % | 0,0074 |
| mélanges de gaussiennes | 12 | 67 % | 75 % | 0,0063 |
| bits indépendants | 4 | 50 % | 50 % | 0,0089 |
| Ising | 8 | 62 % | 75 % | 0,0047 |
| log-normales | 8 | 38 % | 62 % | 0,0284 |
| creuses aléatoires | 4 | 50 % | 100 % | 0,0083 |
