# Robustesse du benchmark : répétitions, dérive et comparaison inter-matériels

## Fiches matériel

`stochastiq.backends` décrit une machine par une **fiche** : portes natives, connectivité, T1, T2, erreurs des portes à 1 et 2 qubits, erreur de lecture, durées des portes et de la lecture, délai entre deux tirages et tarif (par seconde, par tirage, par tâche). Quatre fiches génériques sont fournies :

| Fiche | Technologie | Portes natives | Connectivité |
|---|---|---|---|
| `ibm_heron_like` (type IBM Heron) | supraconducteur | cz, rz, sx, x | ligne |
| `ionq_aria_like` (type IonQ Aria) | ions piégés | rxx, rx, ry, rz | complète |
| `iqm_garnet_like` (type IQM Garnet) | supraconducteur | cz, r | grille carrée |
| `rigetti_ankaa_like` (type Rigetti Ankaa) | supraconducteur | cz, rx, rz | grille carrée |

**Supposition de l'auteur du code, non vérifiée** : les valeurs de ces fiches (T1, T2, erreurs, durées, tarifs) sont des ordres de grandeur génériques inspirés de caractéristiques publiques. Ce ne sont ni des calibrations ni des tarifs réels. Remplacez-les par vos données : `load_profile("ma_fiche.json")` lit une fiche JSON aux mêmes champs. Aucune connexion à une machine réelle n'est faite.

## Protocole de comparaison (run `hardware_compare`, écran « Comparaison de matériels »)

1. L'ansatz est entraîné une fois en simulation idéale (même graine pour toutes les machines).
2. Pour chaque fiche, le circuit des paramètres appris est compilé vers les portes natives et la connectivité de la machine (Qiskit, niveau d'optimisation 1, même graine de transpilation). On rapporte la profondeur, les portes à 1 et 2 qubits et la durée estimée du circuit (chemin critique, `rz` virtuelle de durée nulle, lecture comprise).
3. Toutes les machines passent par **le même simulateur bruité** (qiskit-aer, matrice densité). Le modèle de bruit est construit à partir de la fiche : relaxation thermique (T1, T2) pendant chaque porte, puis dépolarisation qui complète l'erreur de la porte, puis erreur de lecture symétrique.
4. **Mêmes tirages et mêmes graines** : la répétition r échantillonne `eval_shots` tirages avec la graine `seed + r`, identique pour toutes les machines.
5. Résultat par machine : TVD et fidélité (moyenne ± écart-type sur les répétitions), stabilité, temps machine et coût estimés d'une évaluation et d'un entraînement complet sur la machine.

Chaque répétition de chaque machine est enregistrée dans la base de benchmarks : mode `noisy`, backend `fiche:<id>`, snapshot de calibration de la fiche utilisée, `repetition_group` commun aux répétitions.

## Répétitions et dérive

- **Dans un run** : `repetitions` (1 à 10) évaluations par machine. Avec `drift` > 0, chaque répétition utilise une fiche perturbée : taux d'erreur, T1 et T2 multipliés par un facteur log-normal d'écart relatif `drift`, de graine `seed · 1000 + r`, identique pour toutes les machines.
- **Espacées dans le temps** : `scripts/repeat_benchmark.py` évalue la même configuration N fois, à `--interval-minutes` d'intervalle. Il enregistre chaque répétition avec son horodatage et sa calibration, puis affiche moyenne ± écart-type et le verdict de stabilité. Avec une fiche JSON mise à jour entre deux répétitions (calibration du jour), l'espacement mesure une vraie dérive ; avec une fiche fixe, seules les graines et la dérive simulée font varier le résultat.
- **Instabilité** : une configuration est marquée instable si l'écart-type de sa TVD sur les répétitions dépasse `instability_threshold` (0,02 par défaut, réglable). `ml/benchmarks.repetition_stats` calcule ces statistiques sur toute la base.

**Supposition** : la dérive simulée (facteur log-normal indépendant sur chaque grandeur) est une hypothèse de modélisation, pas une mesure de la dérive d'une machine réelle.

## Limites de comparabilité entre fabricants

L'écran et le rapport affichent cet avertissement (`COMPARABILITY_WARNING`) :

> Comparaison entre fabricants indicative seulement. Les machines sont simulées à partir de fiches (moyennes de T1, T2 et des erreurs de portes et de lecture) par un même modèle de bruit (relaxation thermique et dépolarisation indépendantes, sans diaphonie, fuite, erreur cohérente ni dérive pendant l'exécution). Les fiches fournies sont des ordres de grandeur génériques, pas des calibrations ni des tarifs vérifiés. Les compilateurs des fabricants peuvent produire des circuits différents de ceux de Qiskit. Seule une exécution sur chaque machine réelle, avec les mêmes tirages et les mêmes graines, permettrait une comparaison fiable.

## Coût estimé

- Temps machine = circuits × tirages × (durée du circuit + délai entre tirages).
- Circuits d'un entraînement : Adam (gradient par décalage de paramètre) 2 × paramètres + 1 par itération ; SPSA 3 par itération ; COBYLA 1 par itération.
- Coût = tarif par seconde × temps + tarif par tirage × tirages + tarif par tâche × circuits.
