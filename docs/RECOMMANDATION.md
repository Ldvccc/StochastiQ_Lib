# Moteur de recommandation (v0.4)

Question traitée : « le quantique vaut-il le coup pour ma distribution, et quel ansatz et quel matériel choisir ? »

Le moteur v0.4 (`api/stochastiq_api/ml/recommender.py`, route `POST /projects/{id}/recommend`) s'appuie sur la base de benchmarks (`docs/BENCHMARKS.md`). Il s'ajoute à la recommandation v0.3 (run `recommendation`, `docs/PREDICTION.md`), qui reste disponible sans changement.

## Interface commune

```python
recommender.recommend(distribution, Constraints(...)) -> Recommendation
```

- **`distribution`** : vecteur de probabilités, ou descripteurs déjà calculés (`distribution_descriptors`).
- **`Constraints`** :
  - `backend` : `simulateur_ideal`, `aer:<profil>:<topologie>` ou `fiche:<id>` ;
  - `ansatz` autorisés et `max_layers` ;
  - `k` (voisins) et `max_distance` ;
  - `uncertainty_threshold` ;
  - `family` (famille du problème, pour V1).
- **`Recommendation`** :
  - `status` : `ok` ou `insufficient_data` ;
  - `config` (ansatz, couches, perte, optimiseur, backend) ;
  - `predicted` (TVD, et fidélité quand elle est connue) ;
  - `uncertainty` ;
  - `justification` : phrases lisibles ;
  - `alternatives` ;
  - `message` : « Données insuffisantes, lancez un benchmark sur vos données. » quand le moteur refuse de recommander ;
  - `details` : voisins, distances.

`propose_next(distribution, contraintes, n)` donne les prochaines configurations à exécuter (apprentissage actif).

## V0 : base de benchmarks (rang moyen, même taille, plus proches voisins)

1. **Descripteurs** : chaque problème de la base est décrit par le nombre de qubits, l'entropie normalisée, l'information mutuelle moyenne et maximale entre bits, la part du support et la probabilité maximale. Ces descripteurs sont centrés-réduits sur la base.
2. **Voisins** : le moteur retient les `k` problèmes les plus proches (distance euclidienne) parmi les benchmarks du matériel visé. Si ce matériel n'a aucun benchmark, il prend tous ceux du même mode (idéal ou bruité), et la justification le signale.
3. **Prédiction pour chaque configuration** (ansatz, couches, perte, optimiseur) :
   - la TVD moyenne de chaque voisin est pondérée par 1 / (distance + 0,05) ;
   - seules les configurations mesurées sur au moins la moitié du poids des voisins sont retenues.
4. **Ordre des propositions** (`ranking`, « hybrid » par défaut depuis décembre 2026) :
   - en tête, la configuration de meilleur rang moyen sur tous les problèmes de la base. Le rang est rapporté au nombre de configurations mesurées sur chaque problème, et seules comptent les configurations mesurées sur au moins la moitié des problèmes ;
   - ensuite, en alternance, la meilleure sur les problèmes de même taille (regret normalisé moyen : (TVD − meilleure) / (médiane − meilleure) ; à défaut, la taille la plus proche) et la suivante au rang moyen ;
   - `ranking="knn"` rétablit l'ordre d'origine, par TVD prédite croissante.


   Pourquoi : en validation, l'ordre des voisins perdait contre la règle fixe en premier choix (48 % contre 56 %), et aucune variante testée ne battait la règle. Le premier choix est donc la règle apprise sur la base (voir `docs/VALIDATION.md`, « Ordre des propositions »). Chaque proposition porte son origine (`support.source` : « average rank », « same size »).
5. **Incertitude** : écart-type pondéré de la TVD de la configuration entre voisins. Il faut au moins deux voisins mesurés, sinon l'incertitude est infinie.
6. **Données insuffisantes** dans deux cas : le voisin le plus proche est à plus de `max_distance` écarts-types (2 par défaut), ou l'incertitude de la première configuration dépasse `uncertainty_threshold` (0,05 par défaut).

## V1 : modèle de substitution

- **Modèle** : celui de la v0.3 (gradient boosting, intervalle conforme CQR, validations de `docs/PREDICTION.md`). Pour chaque ansatz du catalogue et 1 à `max_layers` couches (4 par défaut), il prédit la TVD et son intervalle.
- **Incertitude** : demi-largeur de l'intervalle 10-90 % quand il est fiable, sinon 2 × l'erreur absolue moyenne de validation du cas.
- **Sous bruit** : la dégradation prédite s'ajoute à la TVD.
- **Fiche matériel** : approchée par un profil de bruit (p1 = erreur à 1 qubit, p2 = erreur à 2 qubits, lecture) et une topologie, la grille carrée étant approchée par un anneau. La justification le dit.
- **Données insuffisantes** : si l'incertitude de la première configuration dépasse le seuil.

**Pourquoi pas de processus gaussien** : décision de l'auteur. V1 enveloppe le modèle existant, déjà validé, plutôt que d'ajouter un modèle à revalider.

**Limite** : V1 ne recommande que la perte KL et l'optimiseur Adam, la seule configuration de la grille sur laquelle le modèle a été entraîné. V0 couvre perte et optimiseur dès que la base en contient : grille étendue de l'étape 5, ou runs des projets.

## Machine sans benchmark (fiche seule)

Quand la base ne contient aucun run sur la fiche demandée (`fiche:<id>`), V0 part des candidats du simulateur idéal et en garde 6 : les 3 premiers de son classement, complétés par les meilleures erreurs prédites. Pour chacun, `sheet_noise` mesure l'erreur que le modèle de bruit de la fiche ajoute au circuit : écart de variation totale entre la simulation bruitée et la simulation exacte, en moyenne sur 3 jeux d'angles aléatoires (résultat en cache). L'erreur prédite vaut **prédiction idéale + 0,5 × cette erreur**, et l'incertitude ajoute 2,8 points en quadrature. Les ansatz personnalisés sont écartés.

Calibration sur 80 entraînements simulés (5 problèmes, 4 circuits, 4 fiches) : erreur absolue moyenne 1,9 point, corrélation 0,95. En laissant chaque problème de côté, le coefficient varie de 0,47 à 0,58 et l'erreur absolue moyenne vaut 2,2 points (écart-type 2,8). Avant, toutes les machines recevaient la même prédiction, alors que, pour un même circuit, l'écart réel moyen entre machines est de 7,3 points. Ces chiffres viennent de machines simulées d'après leur fiche : la note de la recommandation demande une confirmation sur la vraie machine (`scripts/run_on_ibm_qpu.py`).

## Apprentissage actif

`propose_next` classe les configurations par **incertitude / coût** décroissant :
- coût sur une fiche matériel : temps machine estimé d'un entraînement ;
- sinon : nombre de portes à 2 qubits après transpilation + 1.

Les configurations proposées sont celles qui apprennent le plus par unité de coût, ce qui limite les runs sur QPU. Il n'y a pas d'apprentissage par renforcement.

## Route

`POST /projects/{id}/recommend` (droit de lecture), corps :

| Champ | Défaut | Rôle |
|---|---|---|
| `problem_id` | (obligatoire) | problème du projet |
| `engine` | `v0` | `v0` ou `v1` (409 sans modèle de prédiction) |
| `backend` | `simulateur_ideal` | matériel visé |
| `ansatz`, `max_layers` | tous, sans limite (V0) ou 4 (V1) | contraintes |
| `k`, `max_distance`, `uncertainty_threshold` | 5, 2, 0,05 | réglages |
| `n_proposals` | 3 | configurations proposées pour l'apprentissage actif |
| `compare_backends` | aucun | autres matériels à mettre dans le compromis |
| `preference` | 0 | curseur, de 0 (performance) à 1 (économie) |
| `tolerance` | 0,1 | gain relatif minimal exigé du quantique (voir plus bas) |
| `shots` | 1000 | tirages par circuit, pour le coût |

Au démarrage, l'API importe `data/results_grid.csv` dans la base de benchmarks si celle-ci n'a aucune ligne de grille (`BENCHMARKS_SEED_CSV`, vide pour ne rien importer). V0 fonctionne donc dès une installation neuve.

## Compromis qualité / coût et tolérance

Réponse à « le quantique vaut-il le coup ? » (`ml/tradeoff.py`, `ml/pareto.py`), dans le champ `tradeoff` de la route.

1. **Points.** Pour chaque matériel visé (`backend` et `compare_backends`), les 5 meilleures configurations du moteur reçoivent un coût d'entraînement complet (200 itérations) :
   - simulateur idéal : ni temps machine ni coût ni tirages ;
   - fiche matériel : circuit compilé vers les portes natives, temps machine et coût en euros selon la fiche ;
   - profil de bruit `aer:...` : tirages seulement, coût inconnu (signalé dans `notes`).

   Chaque point porte aussi `evaluations`, le nombre de circuits évalués, qui sert de coût entre deux configurations simulées.
2. **Front de Pareto.** On écarte une configuration si une autre est au moins aussi bonne en TVD, fidélité, temps machine, coût, tirages et évaluations, et strictement meilleure sur l'un d'eux. Quand une machine est visée, le simulateur idéal reste hors du front : comme il ne coûte rien, il serait toujours retenu. Il sert alors de référence pour la tolérance.
3. **Curseur.** Le point retenu minimise (1 − p) × TVD normalisée + p × coût normalisé. Les deux grandeurs sont ramenées entre 0 et 1 sur le front (min-max). Le coût est pris en euros, à défaut le temps machine, puis les tirages, puis les évaluations. *Supposition : la somme pondérée est un choix de modélisation, à valider.*
4. **Tolérance.** Le gain relatif vaut (TVD de la référence − TVD du candidat) / max(TVD de la référence ; 0,001). La décision suit trois cas :
   - si le QCBM simulé (même configuration, sans bruit) ne gagne pas au moins la tolérance sur la meilleure méthode classique d'au plus autant de paramètres que le circuit retenu (marginales, Chow-Liu, modèle autorégressif, MPS, RBM ou table exacte, voir `docs/METRIQUES.md`), la recommandation est **la méthode classique**. Quand cette méthode reproduit la cible (TVD ≤ 0,0001, en pratique la table exacte), l'explication le dit sans pourcentage ;
   - sinon, si le point retenu est une machine et qu'elle ne gagne pas au moins la tolérance sur le simulateur, la recommandation est **le simulateur** ;
   - sinon, la recommandation est **le point retenu**.

   Dans tous les cas, l'explication le dit en clair. À 3-8 qubits, une machine bruitée ne fait presque jamais mieux qu'une simulation exacte.
5. **Comparabilité.** Dès qu'une fiche matériel est utilisée, `warning` reprend l'avertissement de `docs/ROBUSTESSE.md`.

Dans l'interface, le panneau « Le quantique vaut-il le coup ? » de l'écran Recommandation regroupe ces réglages : problème, moteur, machines, curseur, tolérance et seuil d'incertitude. Il affiche le verdict, le front et les prochaines configurations à exécuter. Le lien « Rapport imprimable » ouvre `rapport?conseil=…` : le rapport rejoue la requête, puis présente le cadre, le verdict, le front, les coûts, l'avertissement et la méthode. On l'imprime en PDF depuis le navigateur. Son encart « Benchmark study (PDF) » produit en plus les deux documents de l'étude Go / No-Go (synthèse d'une page et rapport complet, comme `scripts/build_study.py`), après un entraînement réel de la configuration conseillée.
