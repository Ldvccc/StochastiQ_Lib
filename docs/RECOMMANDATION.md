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

## V0 : règles et plus proches voisins

1. **Descripteurs** : chaque problème de la base est décrit par le nombre de qubits, l'entropie normalisée, l'information mutuelle moyenne et maximale entre bits, la part du support et la probabilité maximale. Ces descripteurs sont centrés-réduits sur la base.
2. **Voisins** : le moteur retient les `k` problèmes les plus proches (distance euclidienne) parmi les benchmarks du matériel visé. Si ce matériel n'a aucun benchmark, il prend tous ceux du même mode (idéal ou bruité), et la justification le signale.
3. **Classement des configurations** (ansatz, couches, perte, optimiseur) :
   - la TVD moyenne de chaque voisin est pondérée par 1 / (distance + 0,05) ;
   - seules les configurations mesurées sur au moins la moitié du poids des voisins sont classées.
4. **Incertitude** : écart-type pondéré de la TVD de la configuration entre voisins. Il faut au moins deux voisins mesurés, sinon l'incertitude est infinie.
5. **Données insuffisantes** dans deux cas : le voisin le plus proche est à plus de `max_distance` écarts-types (2 par défaut), ou l'incertitude de la première configuration dépasse `uncertainty_threshold` (0,05 par défaut).

## V1 : modèle de substitution

- **Modèle** : celui de la v0.3 (gradient boosting, intervalle conforme CQR, validations de `docs/PREDICTION.md`). Pour chaque ansatz du catalogue et 1 à `max_layers` couches (4 par défaut), il prédit la TVD et son intervalle.
- **Incertitude** : demi-largeur de l'intervalle 10-90 % quand il est fiable, sinon 2 × l'erreur absolue moyenne de validation du cas.
- **Sous bruit** : la dégradation prédite s'ajoute à la TVD.
- **Fiche matériel** : approchée par un profil de bruit (p1 = erreur à 1 qubit, p2 = erreur à 2 qubits, lecture) et une topologie, la grille carrée étant approchée par un anneau. La justification le dit.
- **Données insuffisantes** : si l'incertitude de la première configuration dépasse le seuil.

**Pourquoi pas de processus gaussien** : décision de l'auteur. V1 enveloppe le modèle existant, déjà validé, plutôt que d'ajouter un modèle à revalider.

**Limite** : V1 ne recommande que la perte KL et l'optimiseur Adam, la seule configuration de la grille sur laquelle le modèle a été entraîné. V0 couvre perte et optimiseur dès que la base en contient : grille étendue de l'étape 5, ou runs des projets.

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

Au démarrage, l'API importe `data/results_grid.csv` dans la base de benchmarks si celle-ci n'a aucune ligne de grille (`BENCHMARKS_SEED_CSV`, vide pour ne rien importer). V0 fonctionne donc dès une installation neuve.
