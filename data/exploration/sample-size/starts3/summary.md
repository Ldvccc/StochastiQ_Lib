# Taille d'échantillon et nombre de cases : QCBM contre références classiques

Moyenne ± écart-type sur les partages ; TVD sur la partie de test ; NLL : log-vraisemblance négative moyenne par échantillon de test (∞ : un échantillon tombe sur une case à 0).

## 8 qubits (256 cases), 1,000 échantillons, 200 itérations, 3 départ(s)

| Modèle | TVD test | TVD entraînement | NLL |
|---|---|---|---|
| qcbm | 17.51 ± 1.30 % | 7.70 % | 3.4357 |
| histogram | 17.43 ± 1.58 % | 0.00 % | ∞ |
| histogram_smoothed | 24.43 ± 1.95 % | 12.38 % | 3.5280 |
| kde | 21.06 ± 1.99 % | 15.06 % | 3.4271 |
| rbm | 17.62 ± 1.61 % | 2.31 % | ∞ |
| mps | 19.56 ± 1.68 % | 13.32 % | 3.4658 |
| autoregressive | 17.56 ± 1.51 % | 9.70 % | 3.4374 |
| chow_liu | 20.93 ± 1.32 % | 14.50 % | 3.4656 |
| independent | 83.31 ± 1.15 % | 80.01 % | 5.5495 |

QCBM devant autoregressive (meilleur à budget égal) en TVD : 3 partages sur 5 ; devant tous les modèles classiques en NLL : 1 sur 5.

## 8 qubits (256 cases), 3,000 échantillons, 200 itérations, 3 départ(s)

| Modèle | TVD test | TVD entraînement | NLL |
|---|---|---|---|
| qcbm | 11.43 ± 0.72 % | 4.84 % | 3.4159 |
| histogram | 11.52 ± 0.61 % | 0.00 % | ∞ |
| histogram_smoothed | 13.29 ± 0.20 % | 4.69 % | 3.4425 |
| kde | 11.88 ± 0.48 % | 7.31 % | ∞ |
| rbm | 11.43 ± 0.74 % | 2.13 % | 3.4301 |
| mps | 14.10 ± 1.16 % | 11.79 % | 3.4441 |
| autoregressive | 11.66 ± 0.88 % | 7.33 % | 3.4170 |
| chow_liu | 16.04 ± 1.19 % | 13.78 % | 3.4608 |
| independent | 81.18 ± 0.65 % | 81.50 % | 5.5486 |

QCBM devant rbm (meilleur à budget égal) en TVD : 3 partages sur 5 ; devant tous les modèles classiques en NLL : 2 sur 5.
