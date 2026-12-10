# Métriques de StochastiQ

Ce document définit chaque mesure calculée par `stochastiq`, telle qu'elle est implémentée dans la version 0.1.0. Toutes les simulations sont exactes (vecteur d'état, sans bruit). Les paramètres sont tirés uniformément dans [0, 2π] avec `numpy.random.default_rng(seed)`.

## Expressibilité

Fonction : `expressibility(ansatz, n_samples=2000, n_bins=75, seed=None)`. L'histogramme sous-jacent est donné par `fidelity_histogram`.

Définition de Sim et al. (2019), arXiv:1905.10876 :

1. On tire `n_samples` paires de jeux de paramètres (θ, φ) et on calcule la fidélité F = |⟨ψ(θ)|ψ(φ)⟩|².
2. On construit l'histogramme P_circuit des fidélités sur `n_bins` classes de même largeur dans [0, 1].
3. La référence est la distribution des fidélités entre états de Haar aléatoires, P_Haar(F) = (d − 1)(1 − F)^(d − 2), avec d = 2^n. Sa probabilité par classe [a, b] se calcule avec la fonction de répartition 1 − (1 − F)^(d − 1).
4. L'expressibilité est la divergence de Kullback-Leibler D_KL(P_circuit ‖ P_Haar) = Σ p log(p / q), avec ε = 1e-12 ajouté au numérateur et au dénominateur pour éviter log(0).

Lecture : **plus la valeur est basse, plus l'ansatz est expressif**, car ses états couvrent l'espace de Hilbert de façon plus proche de l'uniforme.

Biais : avec un nombre fini d'échantillons, l'histogramme est bruité et la divergence est surestimée. Deux valeurs ne se comparent qu'à `n_samples` et `n_bins` égaux. Le dashboard affiche un avertissement en dessous de 1000 échantillons, et `compare(..., n_seeds=k)` donne un écart-type sur k graines.

## Capacité d'intrication (Meyer-Wallach)

Fonction : `entangling_capability(ansatz, n_samples=2000, seed=None)`.

Pour un état pur |ψ⟩ à n qubits, la mesure de Meyer-Wallach vaut

Q(ψ) = 2 · (1 − (1/n) Σ_k Tr(ρ_k²)),

où ρ_k est l'état réduit du qubit k. Q vaut 0 pour un état produit et 1 pour un état de Bell ou GHZ. La capacité d'intrication est la moyenne de Q sur `n_samples` jeux de paramètres aléatoires (Sim et al. 2019). Elle est comprise entre 0 et 1.

## Variance du gradient

Fonctions : `gradient_variance(ansatz, n_samples=200, observable="Z0", seed=None)` et `gradient_variance_details(...)`.

Coût : C(θ) = ⟨ψ(θ)| O |ψ(θ)⟩, avec deux observables possibles :

- `"Z0"` (défaut) : O = Z sur le qubit 0. C'est un coût **local** : seuls les paramètres dans le cône causal du qubit 0 influencent le coût. À faible profondeur, un coût local présente peu de plateau stérile.
- `"Zmean"` : O = (1/n) Σ_k Z_k, moyenne des Z sur tous les qubits. C'est une somme de termes locaux.
- `"Zall"` : O = Z ⊗ Z ⊗ … ⊗ Z (`SparsePauliOp("Z" * n)`), produit des Z sur tous les qubits. C'est un coût **global** : il dépend de tous les qubits à la fois, comme un coût calculé sur toute la distribution de sortie (distance en variation totale, divergence KL), ce qui est le cas réel d'un QCBM. Un coût global présente un plateau stérile même à faible profondeur (Cerezo et al. 2021).

Gradient : il est calculé par la **règle du décalage de paramètre**, ∂C/∂θ_p = [C(θ + (π/2) e_p) − C(θ − (π/2) e_p)] / 2. Elle est exacte pour des rotations RX, RY ou RZ dont l'angle est un paramètre seul, utilisé une seule fois. Les autres portes paramétrées lèvent une `ValueError`.

Variance : pour chaque paramètre p, on calcule la variance empirique de ∂C/∂θ_p sur `n_samples` points aléatoires (`numpy.var`, ddof = 0). On en tire :

| Clé | Définition |
|---|---|
| `variance_per_parameter` | variance de chaque paramètre, dans l'ordre de `ansatz.parameters` |
| `mean_variance` | moyenne sur **tous** les paramètres (valeur de `gradient_variance`) |
| `active_mean_variance` | moyenne sur les seuls paramètres **actifs** ; `nan` s'il n'y en a aucun |
| `n_inactive_parameters`, `inactive_fraction` | nombre et part des paramètres inactifs |

### Paramètres inactifs

Un paramètre est inactif si la variance de son gradient est inférieure à 1e-12. C'est le cas d'un RZ appliqué à |0⟩ (simple phase), ou d'un paramètre hors du cône causal de l'observable.

Avec un observable local et une profondeur fixe, la part de paramètres inactifs augmente avec le nombre de qubits. `mean_variance` baisse alors par simple **dilution**, sans perte de signal. `active_mean_variance` isole le signal lié au plateau stérile. C'est la série principale du dashboard, et elle est utilisée en ordonnée du nuage de points expressibilité / variance.

### Plateau stérile et ajustement exponentiel

`gradient_scaling(name, qubit_range, layers, layers_mode, ...)` calcule ces grandeurs pour chaque nombre de qubits n, à nombre de couches fixe (`"fixed"`) ou égal à n (`"linear"`).

`fit_decay(n_qubits, variances)` effectue une régression linéaire de log(variance) sur n, en ignorant les valeurs ≤ 0. Il retourne :

- le facteur par qubit ajouté, exp(pente) ;
- le coefficient de détermination R² ;
- le nombre de points valides. Avec moins de 3 points valides, le facteur vaut `None`.

Le dashboard ne conclut à une décroissance exponentielle nette, et n'emploie le terme « plateau stérile », que si le facteur des **paramètres actifs** est inférieur à 0,8 avec R² > 0,9. Cette conclusion vaut pour la plage de qubits étudiée et l'observable utilisée.

Références : McClean et al., « Barren plateaus in quantum neural network training landscapes », Nature Communications 9, 4812 (2018), arXiv:1803.11173. Cerezo et al., « Cost function dependent barren plateaus in shallow parametrized quantum circuits », Nature Communications 12, 1791 (2021), arXiv:2001.00550 : rôle des observables locales et globales.

## Front de Pareto

`pareto_front(points, minimize_x=True, maximize_y=True)` indique, pour chaque point (x, y), s'il est non dominé. Un point est dominé si un autre point est meilleur ou égal sur x et sur y, et strictement meilleur sur au moins l'un des deux. Deux points identiques ne se dominent pas.

Dans le Comparateur, x est l'expressibilité (à minimiser) et y la variance du gradient sur les paramètres actifs (à maximiser).

## Statistiques de circuit

`circuit_stats(ansatz)` transpile le circuit vers `["ry", "rz", "rx", "cx", "h"]`, au niveau d'optimisation 0, puis compte :

- les qubits et les paramètres ;
- la profondeur ;
- les portes à 2 qubits ;
- les portes par type.

## Coût matériel

Fonction : `hardware_cost(ansatz, topology="line", seed=None)`. La transpilation se fait hors ligne avec `qiskit.transpile`, vers les portes `["cx", "rz", "sx", "x"]`, au niveau d'optimisation 1, avec `seed_transpiler=seed`.

Trois niveaux de mesure (portes à 2 qubits et profondeur) :

| Niveau | Circuit |
|---|---|
| `before` | circuit d'origine (mêmes valeurs que `circuit_stats`) |
| `basis_only` | traduit vers les portes de base, sur un graphe de couplage complet (aucun routage) |
| `after` | transpilé sur la topologie demandée |

Surcoûts :

- `overhead_two_qubit` = portes à 2 qubits `after` / `before` ;
- `routing_overhead_two_qubit` = `after` / `basis_only`, qui isole le seul coût du routage.

Topologies (`list_topologies()`) :

- `line`, `ring` et `full` : autant de qubits que l'ansatz ;
- `heavy_hex` : réseau heavy-hex de distance 3, soit 19 qubits.

Le placement et le routage de Qiskit sont heuristiques : les résultats dépendent de la graine du transpileur. Aucune machine réelle n'est contactée.

## Distributions cibles et caractéristiques d'un problème

Un problème est une distribution sur 2^n chaînes de bits (n de 2 à 8), dans la convention little-endian de Qiskit : l'indice i a le qubit q au bit q, et une chaîne s'écrit qubit n−1 à gauche.

Distributions de référence (`list_distributions()`, `reference_distribution(nom, n, seed)`) : `gaussian`, `bimodal`, `lognormal`, `uniform`, `bars_and_stripes` (n = 4 : grille 2×2, 6 motifs ; n = 6 : grille 2×3, 10 motifs) et `ising_boltzmann` (couplages J_ij ~ N(0, 1) tirés avec la graine, β = 1, spins s = 1 − 2·bit).

Imports : `from_probabilities` (somme égale à 1 à 1e-6 près, sans renormalisation) et `from_samples` (n/d bits par variable, encodage binaire ou de Gray, valeurs hors intervalle refusées).

Caractéristiques (`problem_features`) : `n_qubits` ; `entropy`, entropie de Shannon divisée par n (entre 0 et 1) ; `support_fraction`, part des états de probabilité non nulle ; `max_probability` ; `mean_mutual_information`, information mutuelle moyenne entre paires de bits, en bits.

## Entraînement QCBM

Fonction : `train_qcbm(ansatz, cible, loss, optimizer, max_iter, learning_rate, shots, seed)`. Le modèle est la distribution de mesure p(θ) de l'ansatz.

Pertes :

- `kl` : KL(t ‖ p) = Σ t log(t / (p + ε)), avec ε = 1e-12 ;
- `mmd` : MMD² = (p − t)ᵀ K (p − t), noyau gaussien sur la distance de Hamming, mélange des bandes passantes σ² ∈ {0,25 ; 1 ; 4} (Liu et Wang, 2018) ;
- `tvd` : ½ Σ |p − t|, non dérivable, donc permise seulement avec SPSA et COBYLA.

Gradients exacts par la règle du décalage de paramètre appliquée aux probabilités, ∂p/∂θ_k = (p(θ + π/2·e_k) − p(θ − π/2·e_k)) / 2, puis règle de la chaîne.

Optimiseurs :

- `adam` : β1 = 0,9, β2 = 0,999 ;
- `spsa` : gains a_k = lr / (k + 1 + A)^0,602 avec A = max_iter / 10, et c_k = 0,2 / (k + 1)^0,101 ;
- `cobyla` : `scipy.optimize.minimize`, rayon initial égal au pas.

Paramètres initiaux uniformes dans [0, 2π] (`default_rng(seed)`). Avec `shots`, les probabilités sont estimées par tirages pendant l'entraînement ; les métriques finales sont toujours calculées sur les probabilités exactes.

Métriques finales (`distribution_metrics`) : KL(cible ‖ modèle), TVD et distance de Hellinger, sqrt(1 − Σ sqrt(p·t)), entre 0 et 1.

## Références classiques

`classical_baselines(cible, max_parameters=m)` ajuste des modèles classiques au maximum de vraisemblance sur la cible. Deux références simples, toujours données :

- **marginales indépendantes** : produit des lois de chaque bit (n paramètres) ;
- **arbre de Chow-Liu** : arbre couvrant de poids maximal pour l'information mutuelle entre bits (algorithme de Prim depuis le qubit 0), puis lois conditionnelles le long de l'arbre (1 + 2(n − 1) paramètres).

Quatre références fortes (décembre 2026), les modèles génératifs qu'un client utiliserait à la place d'une QCBM :

- **modèle autorégressif** : chaque bit est une régression logistique des bits précédents (n(n + 1)/2 paramètres, problème convexe) ;
- **réseau de tenseurs (MPS)** en machine de Born, p(x) = ψ(x)² / Z : le pendant classique exact d'une QCBM, de dimension de liaison χ (2·Σ χ_k χ_{k+1} paramètres) ;
- **machine de Boltzmann restreinte (RBM)** à h unités cachées (n·h + n + h paramètres), vraisemblance exacte par énumération des 2^n états ;
- **table exacte** des probabilités (2^n − 1 paramètres), qui reproduit toute cible.

MPS et RBM, non convexes, sont ajustés par L-BFGS depuis 3 initialisations fixées par la graine. Un ajustement peut rester dans un minimum local : la TVD d'une référence forte est une borne haute de ce que ce modèle peut faire.

**Budget de paramètres.** La table exacte reproduit toute cible : une QCBM ne se compare utilement qu'à des modèles classiques de même taille. Avec `max_parameters`, les références fortes de plus de `m` paramètres sont omises ; MPS et RBM prennent la plus grande taille qui tient ; la table n'est donnée que si 2^n − 1 ≤ m. L'API passe toujours le nombre de paramètres du circuit comparé : entraînement, verdict de la recommandation, compromis qualité / coût et comparaison de matériels.

L'écran Entraînement compare l'ansatz à la meilleure référence (TVD la plus basse), avec la règle des 10 % : l'ansatz fait mieux si sa TVD est sous 0,9 × la meilleure, moins bien au-delà de 1,1 ×, et lui est équivalent entre les deux. Résultat sur les 50 problèmes de validation : `docs/VALIDATION.md`, « Quantique contre classique ».

## Bruit simulé

Option `noise` (qiskit-aer). Le circuit est transpilé comme pour le coût matériel (portes cx, rz, sx et x, niveau 1, `seed_transpiler`), sur une ligne, un anneau ou une connectivité complète, puis simulé en matrice densité :

- dépolarisation à 1 qubit de taux p1 sur sx et x (rz est supposée virtuelle, donc sans erreur) ;
- dépolarisation à 2 qubits de taux p2 sur cx ;
- erreur de lecture symétrique de taux p_lecture sur chaque qubit, appliquée aux probabilités.

| Profil | p1 | p2 | Lecture |
|---|---|---|---|
| faible | 1e-4 | 5e-4 | 1e-3 |
| moyen | 1e-3 | 5e-3 | 1e-2 |
| fort | 1e-2 | 2e-2 | 5e-2 |

Ces valeurs sont des **ordres de grandeur, pas des calibrations** de machines réelles. Un profil personnalisé `{p1, p2, readout}` (chaque taux entre 0 et 0,5) est accepté. L'hexagone lourd (19 qubits) est refusé : sa matrice densité, 2^19 × 2^19, n'est pas simulable ici. Les probabilités sont remises dans l'ordre logique des qubits grâce au placement final du transpileur.

- `noisy_probabilities(ansatz, params, profil, topologie, seed)` : distribution bruitée pour des paramètres donnés.
- `noisy_tvd(ansatz, profil, topologie, n_samples, seed)` : TVD moyenne entre sortie idéale et sortie bruitée, sur des paramètres tirés uniformément dans [0, 2π] (carte « Dégradation sous bruit » du diagnostic).
- Évaluation sous bruit d'un entraînement : KL, TVD et Hellinger de la distribution bruitée obtenue avec les paramètres appris. La **dégradation** est la TVD bruitée moins la TVD exacte.
- `gate_count_fidelity(comptes, profil, n)` : (1 − p1)^n1 · (1 − p2)^n2 · (1 − p_lecture)^n, n1 et n2 comptant les portes sx et x, et cx, du circuit transpilé (`transpiled_gate_counts`). C'est une référence grossière (erreurs indépendantes), utilisée par l'IA de prédiction.

## Prédiction et recommandation

L'IA prédit la TVD finale après entraînement exact et la dégradation sous bruit, avec un intervalle 10-90 % calibré par CQR. Méthode, résultats de validation et limites : [`PREDICTION.md`](PREDICTION.md).

Règles de décision de la recommandation (`api/stochastiq_api/ml/recommendation.py`) : les ansatz sont classés par TVD (sous bruit si un profil est choisi), mesurée si un entraînement existe dans le projet, prédite sinon. Le verdict dépend de la nature de la preuve du premier :
- valeur mesurée : règle des 10 % (« se justifie » sous 0,9 × la meilleure TVD classique, « ne se justifie pas » au-delà de 1,1 ×, sinon « équivalent au classique ») ;
- valeur prédite avec intervalle fiable : borne haute sous la TVD classique, ou borne basse au-dessus, sinon « Indéterminé » ;
- valeur prédite sans intervalle fiable : marge de 2 × l'erreur moyenne de validation, verdicts « probablement », sinon « Indéterminé ».

Un ansatz dont l'intervalle effectif (point, intervalle ou valeur ± marge) recoupe celui du premier lui est « indistinguable ». Pour « Indéterminé », les ansatz encore ouverts sont ceux qui n'ont aucun entraînement dans le projet et dont l'intervalle effectif contient la TVD classique ; seuls les mieux classés d'entre eux sont proposés à l'entraînement, budget // 200 au plus (400 itérations : 2 entraînements). Un ansatz déjà entraîné, même si sa dégradation sous bruit est prédite, n'est jamais proposé. Détails et motif : [`PREDICTION.md`](PREDICTION.md).

## Conventions des ansatz

Les 7 ansatz (`list_ansatz()`) sont définis d'après le rapport QCBM Lab, section 2.4. Leur définition complète figure dans la docstring de [`src/stochastiq/ansatz.py`](../src/stochastiq/ansatz.py) : rotations par couche, entangleurs, cas n = 1 et n = 2.

Chaque couche l = 0..L−1 applique les k rotations de l'ansatz sur chaque qubit j, puis ses CNOT. Le paramètre de la rotation r du qubit j dans la couche l a l'indice ((l · n) + j) · k + r : c'est un tableau de forme (L, n, k) aplati.

`basic_entangler` et `strongly_entangling` sont vérifiés contre les gabarits PennyLane `BasicEntanglerLayers` (rotation RX) et `StronglyEntanglingLayers`. Les cinq autres sont vérifiés contre des circuits écrits avec des portes PennyLane (`tests/test_ansatz_pennylane.py`, ignoré si PennyLane n'est pas installé). Qiskit est little-endian : l'ordre des qubits est inversé avant la comparaison.
