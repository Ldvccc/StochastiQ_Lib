| Indicateur | Recommandeur V0 (ordre « hybrid ») | Règle fixe | Hasard |
|---|---|---|---|
| Top-1 (configuration optimale, à 0,001 près) | 50 % | 50 % | 6 % |
| Top-3 | 77 % | 73 % | |
| Quasi optimal (regret ≤ 0,01) | 62 % | | |
| Regret moyen en TVD (top-1) | 0,0163 | 0,0163 | 0,3475 |
| Regret médian / maximal en TVD | 0,0015 / 0,1021 | | |
| Regret moyen en TVD (meilleure des 3) | 0,0066 | 0,0038 | |
| Regret moyen en fidélité | 0,0036 | | |
| Entraînements évités (top-3 au lieu de l'exhaustif) | 98 % | | |
| Circuits évalués évités | 87 % | | |

Recommandations jugées fiables (incertitude sous le seuil) : 77 % des problèmes ; top-1 60 %, regret moyen 0,0091.

| Qubits | Problèmes | Top-1 | Top-3 | Regret moyen V0 | Regret moyen règle fixe |
|---|---|---|---|---|---|
| 3 | 6 | 100 % | 100 % | 0,0000 | 0,0000 |
| 4 | 7 | 71 % | 100 % | 0,0174 | 0,0174 |
| 5 | 6 | 0 % | 50 % | 0,0100 | 0,0100 |
| 6 | 7 | 29 % | 57 % | 0,0347 | 0,0347 |

| Famille | Problèmes | Top-1 | Top-3 | Regret moyen V0 |
|---|---|---|---|---|
| Bars-and-Stripes | 2 | 50 % | 50 % | 0,0456 |
| bits indépendants | 4 | 50 % | 50 % | 0,0089 |
| Ising | 8 | 62 % | 88 % | 0,0047 |
| log-normales | 8 | 38 % | 88 % | 0,0284 |
| creuses aléatoires | 4 | 50 % | 75 % | 0,0083 |
