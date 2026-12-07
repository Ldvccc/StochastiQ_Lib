| Indicateur | Recommandeur V0 | Règle fixe | Hasard |
|---|---|---|---|
| Top-1 (configuration optimale, à 0,001 près) | 50 % | 50 % | 6 % |
| Top-3 | 62 % | | |
| Quasi optimal (regret ≤ 0,01) | 62 % | | |
| Regret moyen en TVD (top-1) | 0,0177 | 0,0163 | 0,3475 |
| Regret médian / maximal en TVD | 0,0014 / 0,0978 | | |
| Regret moyen en TVD (meilleure des 3) | 0,0046 | | |
| Regret moyen en fidélité | 0,0124 | | |
| Entraînements évités (top-3 au lieu de l'exhaustif) | 98 % | | |
| Circuits évalués évités | 87 % | | |

Recommandations jugées fiables (incertitude sous le seuil) : 69 % des problèmes ; top-1 61 %, regret moyen 0,0097.

| Qubits | Problèmes | Top-1 | Top-3 | Regret moyen V0 | Regret moyen règle fixe |
|---|---|---|---|---|---|
| 3 | 6 | 100 % | 100 % | 0,0000 | 0,0000 |
| 4 | 7 | 86 % | 100 % | 0,0011 | 0,0174 |
| 5 | 6 | 0 % | 17 % | 0,0137 | 0,0100 |
| 6 | 7 | 14 % | 29 % | 0,0529 | 0,0347 |

| Famille | Problèmes | Top-1 | Top-3 | Regret moyen V0 |
|---|---|---|---|---|
| Bars-and-Stripes | 2 | 50 % | 50 % | 0,0491 |
| bits indépendants | 4 | 50 % | 50 % | 0,0161 |
| Ising | 8 | 62 % | 75 % | 0,0119 |
| log-normales | 8 | 50 % | 62 % | 0,0170 |
| creuses aléatoires | 4 | 25 % | 50 % | 0,0167 |
