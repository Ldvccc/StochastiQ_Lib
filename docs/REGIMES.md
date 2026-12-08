# Dans quels régimes un QCBM peut-il battre le classique ?

Exploration du 7 décembre 2026, après l'ajout des références classiques fortes
(voir `VALIDATION.md`, « Quantique contre classique »). Sur les 50 problèmes de
validation (3 à 6 qubits), le meilleur QCBM perd contre une référence forte de
même budget sur 49 problèmes. Deux questions restaient ouvertes :

1. **Taille** : l'écart se resserre-t-il quand le nombre de qubits augmente ?
2. **Données rares** : avec peu d'échantillons, le petit nombre de paramètres du QCBM le protège-t-il mieux du surapprentissage ?

Script : `scripts/explore_regimes.py`. Résultats : `data/exploration/regimes/`
(`scaling.csv`, `samples.csv`, `summary.md`).

## Protocole

- **QCBM** : hardware_efficient, 3 couches, soit 6n paramètres. Entraînement KL/Adam (pas 0,1), 300 itérations. On garde la meilleure de 2 graines, choisie sur l'ajustement aux données d'entraînement.
- **Références** : marginales, Chow-Liu, autorégressif, MPS, RBM et table exacte, avec au plus autant de paramètres que le circuit (`classical_baselines(…, max_parameters=6n)`). La meilleure est choisie de la même façon.
- **Issue** : on compare la TVD du QCBM à celle de la meilleure référence, avec la même règle des 10 % que la validation :
  - le QCBM gagne si sa TVD est inférieure à 0,9 × celle de la référence ;
  - le classique gagne si elle dépasse 1,1 × ;
  - entre les deux, les modèles sont équivalents.
- **Cibles** :
  - gaussienne, bimodale, log-normale, Boltzmann d'Ising (formules de `stochastiq.distributions`) ;
  - `quantum_native` : la distribution de mesure du même circuit, à angles aléatoires. C'est le terrain du QCBM par construction, et il sert de témoin.
- La bibliothèque limite les distributions à 8 qubits ; le script lève cette limite pour lui seul.

## 1. Passage à l'échelle (distribution exacte, 4 à 12 qubits)

Le tableau donne la TVD à la cible. Entre parenthèses : le nombre de paramètres, puis le nom de la meilleure référence.

| Cible | 6 qubits | 8 qubits | 10 qubits | 12 qubits |
|---|---|---|---|---|
| gaussienne : QCBM / classique | 0,026 / 0,002 (RBM) | 0,030 / 0,002 | 0,070 / 0,002 | 0,018 / 0,002 |
| bimodale | 0,020 / 0,006 | 0,035 / 0,007 | 0,017 / 0,007 | 0,030 / 0,008 |
| log-normale | 0,051 / 0,016 | 0,097 / 0,018 | 0,051 / 0,015 | 0,050 / 0,021 |
| Ising | 0,039 / 0,000 | 0,004 / 0,000 | 0,187 / 0,025 | 0,373 / 0,015 |
| **quantum_native** | **0,067 / 0,085** | 0,136 / 0,149 | **0,196 / 0,293** | **0,321 / 0,371** |

- **Distributions « classiques »** : le classique gagne dans les 20 cas.
  - L'écart ne se resserre pas avec n : à 12 qubits, le QCBM est 2 à 8 fois moins précis sur les lois lisses et 24 fois moins précis sur Ising.
  - Sur Ising, l'écart se creuse, parce que le circuit s'entraîne de plus en plus mal.
  - Une RBM de 64 paramètres reproduit la gaussienne à 12 qubits (4 096 états) avec une TVD de 0,002.
- **Témoin quantique** : le QCBM gagne à 6, 10 et 12 qubits (de 13 à 33 % de TVD en moins) et fait jeu égal à 8 qubits.
  - C'est le seul régime où il est devant.
  - Même là, il reste loin de sa propre cible (TVD 0,32 à 12 qubits) alors qu'elle est exactement dans sa classe de modèles. La limite n'est donc pas ce qu'il peut représenter mais ce qu'il arrive à apprendre (paysage d'optimisation difficile, plateaux).

## 2. Apprentissage sur N échantillons (8 qubits)

Ici, les modèles sont ajustés sur l'histogramme de N tirages, puis évalués contre la vraie distribution. On compare le QCBM (48 paramètres) à la meilleure référence choisie sur l'échantillon, sans connaître la vérité.

- Le QCBM gagne **4 tirages sur 30**, presque tous à N = 100 ou 1 000.
- Il n'a pas d'avantage systématique ; à N = 10 000, le classique est devant partout.
- L'histogramme brut (255 paramètres) est de loin le pire à petit N, ce qui confirme qu'un modèle compact sert à quelque chose. Mais la RBM ou le modèle autorégressif de même taille offrent la même protection que le QCBM.

## Lecture

1. **Sur des données d'origine classique** (lois de prix, mélanges, Ising), le classique gagne, à toutes les tailles testées et quelle que soit la quantité de données. L'écart ne se resserre pas avec la taille.
2. **Le seul régime favorable au QCBM** est celui de données à structure quantique, c'est-à-dire produites par un système quantique. Même là, le gain est modeste et limité par l'entraînement.
3. **Limites de l'exploration** :
   - un seul ansatz, 2 graines et 300 itérations ;
   - au plus 12 qubits, parce qu'il faut la distribution exacte pour mesurer la TVD.
   
   Au-delà d'une trentaine de qubits, ni la simulation du circuit ni le calcul exact de la TVD ne sont possibles. C'est là que se jouerait un éventuel avantage, et cet outil ne peut pas le mesurer.

**Conséquence** : la valeur du produit est le verdict honnête et le modèle classique livré, pas la promesse quantique. Voir `PISTES.md`.

## Reproduire

    .venv\Scripts\python -X utf8 scripts\explore_regimes.py --workers 10

Durée : environ une heure avec 10 processus (les runs à 12 qubits dominent).
L'option `--report-only` régénère `summary.md` à partir des CSV.
