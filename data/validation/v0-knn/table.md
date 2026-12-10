| Indicateur | Recommandeur V0 (ordre « knn ») | Règle fixe | Hasard |
|---|---|---|---|
| Top-1 (configuration optimale, à 0,001 près) | 48 % | 56 % | 5 % |
| Top-3 | 66 % | 74 % | |
| Quasi optimal (regret ≤ 0,01) | 68 % | | |
| Regret moyen en TVD (top-1) | 0,0118 | 0,0118 | 0,2912 |
| Regret médian / maximal en TVD | 0,0015 / 0,0843 | | |
| Regret moyen en TVD (meilleure des 3) | 0,0035 | 0,0035 | |
| Regret moyen en fidélité | 0,0053 | | |
| Entraînements évités (top-3 au lieu de l'exhaustif) | 98 % | | |
| Circuits évalués évités | 87 % | | |

Recommandations jugées fiables (incertitude sous le seuil) : 88 % des problèmes ; top-1 52 %, regret moyen 0,0108.

| Qubits | Problèmes | Top-1 | Top-3 | Regret moyen V0 | Regret moyen règle fixe |
|---|---|---|---|---|---|
| 3 | 12 | 100 % | 100 % | 0,0000 | 0,0000 |
| 4 | 13 | 85 % | 100 % | 0,0018 | 0,0094 |
| 5 | 12 | 8 % | 50 % | 0,0092 | 0,0067 |
| 6 | 13 | 0 % | 15 % | 0,0350 | 0,0297 |

| Famille | Problèmes | Top-1 | Top-3 | Regret moyen V0 |
|---|---|---|---|---|
| Bars-and-Stripes | 2 | 50 % | 50 % | 0,0011 |
| gaussiennes | 12 | 50 % | 75 % | 0,0111 |
| mélanges de gaussiennes | 12 | 50 % | 67 % | 0,0073 |
| bits indépendants | 4 | 50 % | 50 % | 0,0172 |
| Ising | 8 | 50 % | 75 % | 0,0141 |
| log-normales | 8 | 50 % | 50 % | 0,0083 |
| creuses aléatoires | 4 | 25 % | 75 % | 0,0292 |
