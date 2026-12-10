# Régimes QCBM contre références classiques fortes (même budget de paramètres)

QCBM : hardware_efficient, 3 couches (6n paramètres), KL/Adam, 300 itérations, meilleure de 2 graines.
Issue : QCBM meilleur si sa TVD < 0.9 × celle de la meilleure référence, classique si > 1.1 ×.

## 1. Passage à l'échelle (distribution exacte)

| Cible | Qubits | QCBM (TVD, param.) | Meilleure référence (TVD, param.) | Issue |
|---|---|---|---|---|
| bimodal | 4 | 0.0013 (24) | exact_table 0.0000 (15) | classique |
| bimodal | 6 | 0.0204 (36) | rbm 0.0063 (34) | classique |
| bimodal | 8 | 0.0351 (48) | rbm 0.0067 (44) | classique |
| bimodal | 10 | 0.0173 (60) | rbm 0.0069 (54) | classique |
| bimodal | 12 | 0.0300 (72) | rbm 0.0081 (64) | classique |
| gaussian | 4 | 0.0000 (24) | exact_table 0.0000 (15) | classique |
| gaussian | 6 | 0.0257 (36) | rbm 0.0024 (34) | classique |
| gaussian | 8 | 0.0298 (48) | rbm 0.0023 (44) | classique |
| gaussian | 10 | 0.0697 (60) | rbm 0.0024 (54) | classique |
| gaussian | 12 | 0.0179 (72) | rbm 0.0023 (64) | classique |
| ising | 4 | 0.0001 (24) | exact_table 0.0000 (15) | classique |
| ising | 6 | 0.0386 (36) | rbm 0.0002 (34) | classique |
| ising | 8 | 0.0044 (48) | autoregressive 0.0004 (36) | classique |
| ising | 10 | 0.1873 (60) | autoregressive 0.0250 (55) | classique |
| ising | 12 | 0.3732 (72) | rbm 0.0154 (64) | classique |
| lognormal | 4 | 0.0019 (24) | exact_table 0.0000 (15) | classique |
| lognormal | 6 | 0.0508 (36) | rbm 0.0163 (34) | classique |
| lognormal | 8 | 0.0967 (48) | rbm 0.0181 (44) | classique |
| lognormal | 10 | 0.0512 (60) | rbm 0.0152 (54) | classique |
| lognormal | 12 | 0.0500 (72) | rbm 0.0209 (64) | classique |
| quantum_native | 4 | 0.0081 (24) | exact_table 0.0000 (15) | classique |
| quantum_native | 6 | 0.0671 (36) | rbm 0.0848 (34) | QCBM |
| quantum_native | 8 | 0.1361 (48) | rbm 0.1493 (44) | équivalents |
| quantum_native | 10 | 0.1963 (60) | autoregressive 0.2927 (55) | QCBM |
| quantum_native | 12 | 0.3214 (72) | rbm 0.3712 (64) | QCBM |

## 2. Apprentissage sur N échantillons (8 qubits, TVD à la vraie distribution, moyenne de 2 tirages)

| Cible | N | QCBM | Meilleure référence (choisie sur l'échantillon) | Meilleure référence a posteriori | Histogramme (2^n − 1 param.) | Tirages gagnés par le QCBM |
|---|---|---|---|---|---|---|
| bimodal | 100 | 0.3346 | rbm 0.3312 | 0.2328 | 0.5916 | 0/2 |
| bimodal | 1000 | 0.0974 | rbm 0.0876 | 0.0696 | 0.1881 | 0/2 |
| bimodal | 10000 | 0.0485 | rbm 0.0316 | 0.0259 | 0.0575 | 0/2 |
| gaussian | 100 | 0.3086 | rbm 0.2888 | 0.2135 | 0.5349 | 0/2 |
| gaussian | 1000 | 0.0729 | rbm 0.0837 | 0.0745 | 0.1717 | 1/2 |
| gaussian | 10000 | 0.0378 | autoregressive/rbm 0.0279 | 0.0274 | 0.0551 | 0/2 |
| ising | 100 | 0.0908 | autoregressive/rbm 0.1057 | 0.1057 | 0.1057 | 1/2 |
| ising | 1000 | 0.0258 | autoregressive/rbm 0.0277 | 0.0277 | 0.0275 | 1/2 |
| ising | 10000 | 0.0108 | rbm 0.0086 | 0.0083 | 0.0085 | 0/2 |
| lognormal | 100 | 0.2516 | rbm 0.2761 | 0.2291 | 0.4285 | 1/2 |
| lognormal | 1000 | 0.1093 | rbm 0.0843 | 0.0843 | 0.1524 | 0/2 |
| lognormal | 10000 | 0.0998 | rbm 0.0289 | 0.0289 | 0.0501 | 0/2 |
| quantum_native | 100 | 0.3131 | rbm 0.3251 | 0.3131 | 0.4786 | 0/2 |
| quantum_native | 1000 | 0.1989 | rbm 0.1700 | 0.1700 | 0.1598 | 0/2 |
| quantum_native | 10000 | 0.1610 | rbm 0.1476 | 0.1476 | 0.0452 | 0/2 |
