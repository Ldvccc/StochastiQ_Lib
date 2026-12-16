# Taille d'échantillon et nombre de cases : QCBM contre références classiques

Lecture (15 décembre 2026, données générées, pas des données de marché) :

- **6 qubits** : en TVD, QCBM, histogramme, RBM et modèle autorégressif sont à égalité à toutes les tailles ; d'un partage à l'autre, l'erreur varie plus que l'écart entre eux. En log-vraisemblance, le QCBM est devant tous les modèles classiques (KDE et histogramme lissé compris) dans 4 partages sur 5 à 1 000 et 3 000 échantillons, mais d'environ 0,01 puis 0,001 nat par échantillon : un effet réel mais très petit, qui disparaît à 10 000.
- **8 qubits** : l'hypothèse « beaucoup de cases, peu de données, avantage au QCBM » ne se vérifie pas telle quelle. Le QCBM s'ajuste mal (erreur d'entraînement de 4 à 25 %, contre 1 à 3 % pour la RBM) : c'est un problème d'optimisation, pas de généralisation. Un départ aléatoire (graine 2) reste bloqué vers 23-25 % même avec 1 000 itérations (`long/`). Avec 3 départs par entraînement, en gardant le meilleur sur l'entraînement (`starts3/`), les échecs disparaissent : le QCBM rejoint exactement les meilleurs modèles classiques (n = 1 000 : 17,5 % contre 17,4 % pour l'histogramme ; n = 3 000 : 11,4 % contre 11,4 % pour la RBM), sans les dépasser. Environ un départ sur cinq reste bloqué : un seul départ pénalise le QCBM d'environ 15 % en moyenne.
- **KDE** : à ce découpage en cases, elle ne bat ni l'histogramme ni la RBM en TVD ; elle évite les cases vides.

Moyenne ± écart-type sur les partages ; TVD sur la partie de test ; NLL : log-vraisemblance négative moyenne par échantillon de test (∞ : un échantillon tombe sur une case à 0).

## 6 qubits (64 cases), 1,000 échantillons, 200 itérations

| Modèle | TVD test | TVD entraînement | NLL |
|---|---|---|---|
| qcbm | 8.59 ± 2.14 % | 1.91 % | 2.1890 |
| histogram | 8.62 ± 2.04 % | 0.00 % | ∞ |
| histogram_smoothed | 10.02 ± 1.70 % | 3.35 % | 2.2099 |
| kde | 12.27 ± 1.12 % | 10.85 % | 2.2039 |
| rbm | 8.62 ± 2.03 % | 0.01 % | ∞ |
| mps | 9.26 ± 1.97 % | 3.22 % | 2.2152 |
| autoregressive | 9.16 ± 2.32 % | 3.46 % | 2.1991 |
| chow_liu | 11.80 ± 2.20 % | 6.60 % | 2.2211 |
| independent | 78.78 ± 0.59 % | 76.53 % | 4.1626 |

QCBM devant rbm (meilleur à budget égal) en TVD : 3 partages sur 5 ; devant tous les modèles classiques en NLL : 4 sur 5.

## 6 qubits (64 cases), 3,000 échantillons, 200 itérations

| Modèle | TVD test | TVD entraînement | NLL |
|---|---|---|---|
| qcbm | 5.41 ± 1.36 % | 1.24 % | 2.1677 |
| histogram | 5.51 ± 1.48 % | 0.00 % | ∞ |
| histogram_smoothed | 5.89 ± 1.49 % | 1.17 % | 2.1724 |
| kde | 6.67 ± 1.24 % | 4.71 % | 2.1752 |
| rbm | 5.53 ± 1.49 % | 0.05 % | 2.1838 |
| mps | 6.04 ± 1.70 % | 2.67 % | 2.1783 |
| autoregressive | 5.64 ± 1.73 % | 2.14 % | 2.1688 |
| chow_liu | 8.51 ± 0.88 % | 6.55 % | 2.1979 |
| independent | 78.39 ± 0.91 % | 78.12 % | 4.1624 |

QCBM devant rbm (meilleur à budget égal) en TVD : 2 partages sur 5 ; devant tous les modèles classiques en NLL : 4 sur 5.

## 6 qubits (64 cases), 10,000 échantillons, 200 itérations

| Modèle | TVD test | TVD entraînement | NLL |
|---|---|---|---|
| qcbm | 3.08 ± 0.97 % | 1.49 % | 2.1424 |
| histogram | 2.90 ± 1.08 % | 0.00 % | ∞ |
| histogram_smoothed | 3.05 ± 1.09 % | 0.36 % | 2.1401 |
| kde | 4.29 ± 1.06 % | 2.98 % | 2.1403 |
| rbm | 2.91 ± 1.09 % | 0.10 % | 2.1412 |
| mps | 3.85 ± 0.40 % | 2.62 % | 2.1438 |
| autoregressive | 3.41 ± 0.91 % | 2.18 % | 2.1428 |
| chow_liu | 6.57 ± 1.27 % | 6.67 % | 2.1638 |
| independent | 78.43 ± 0.41 % | 78.19 % | 4.1556 |

QCBM devant rbm (meilleur à budget égal) en TVD : 2 partages sur 5 ; devant tous les modèles classiques en NLL : 1 sur 5.

## 8 qubits (256 cases), 1,000 échantillons, 200 itérations

| Modèle | TVD test | TVD entraînement | NLL |
|---|---|---|---|
| qcbm | 20.43 ± 5.63 % | 12.18 % | 3.4729 |
| histogram | 17.43 ± 1.58 % | 0.00 % | ∞ |
| histogram_smoothed | 24.43 ± 1.95 % | 12.38 % | 3.5280 |
| kde | 21.06 ± 1.99 % | 15.06 % | 3.4271 |
| rbm | 17.62 ± 1.61 % | 2.31 % | ∞ |
| mps | 19.56 ± 1.68 % | 13.32 % | 3.4658 |
| autoregressive | 17.56 ± 1.51 % | 9.70 % | 3.4374 |
| chow_liu | 20.93 ± 1.32 % | 14.50 % | 3.4656 |
| independent | 83.31 ± 1.15 % | 80.01 % | 5.5495 |

QCBM devant autoregressive (meilleur à budget égal) en TVD : 2 partages sur 5 ; devant tous les modèles classiques en NLL : 1 sur 5.

## 8 qubits (256 cases), 3,000 échantillons, 200 itérations

| Modèle | TVD test | TVD entraînement | NLL |
|---|---|---|---|
| qcbm | 14.75 ± 6.96 % | 9.29 % | 3.4506 |
| histogram | 11.52 ± 0.61 % | 0.00 % | ∞ |
| histogram_smoothed | 13.29 ± 0.20 % | 4.69 % | 3.4425 |
| kde | 11.88 ± 0.48 % | 7.31 % | ∞ |
| rbm | 11.43 ± 0.74 % | 2.13 % | 3.4301 |
| mps | 14.10 ± 1.16 % | 11.79 % | 3.4441 |
| autoregressive | 11.66 ± 0.88 % | 7.33 % | 3.4170 |
| chow_liu | 16.04 ± 1.19 % | 13.78 % | 3.4608 |
| independent | 81.18 ± 0.65 % | 81.50 % | 5.5486 |

QCBM devant rbm (meilleur à budget égal) en TVD : 2 partages sur 5 ; devant tous les modèles classiques en NLL : 1 sur 5.

## 8 qubits (256 cases), 10,000 échantillons, 200 itérations

| Modèle | TVD test | TVD entraînement | NLL |
|---|---|---|---|
| qcbm | 10.73 ± 7.14 % | 9.64 % | 3.4045 |
| histogram | 5.77 ± 0.63 % | 0.00 % | ∞ |
| histogram_smoothed | 6.29 ± 0.60 % | 1.45 % | 3.3658 |
| kde | 6.84 ± 1.19 % | 5.02 % | 3.3605 |
| rbm | 5.85 ± 0.47 % | 1.54 % | 3.3584 |
| mps | 11.35 ± 0.37 % | 10.75 % | 3.3952 |
| autoregressive | 7.89 ± 0.61 % | 6.59 % | 3.3751 |
| chow_liu | 13.01 ± 0.64 % | 12.47 % | 3.4149 |
| independent | 81.28 ± 0.32 % | 80.88 % | 5.5418 |

QCBM devant rbm (meilleur à budget égal) en TVD : 0 partages sur 5 ; devant tous les modèles classiques en NLL : 0 sur 5.
