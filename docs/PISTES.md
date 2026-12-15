# Pistes : quoi faire de StochastiQ

Note de travail pour l'équipe (7 décembre 2026). Elle part de ce que les
mesures disent (`VALIDATION.md`, `REGIMES.md`), pas de ce qu'on aimerait
qu'elles disent.

## Ce qu'on sait maintenant

- **À budget de paramètres égal**, un modèle classique (RBM, autorégressif, MPS) bat le meilleur QCBM :
  - sur 49 des 50 problèmes de validation ;
  - sur toutes les distributions classiques de 4 à 12 qubits ;
  - avec peu de données comme avec beaucoup.
- **L'écart ne se resserre pas** quand la taille augmente.
- **Le QCBM n'est devant que sur des données à structure quantique**, et de peu.
- **Le produit fonctionne** :
  - diagnostic des circuits ;
  - recommandation de configuration, aussi bonne que la meilleure règle fixe ;
  - comparaison de machines et de coûts ;
  - verdict quantique ou classique, avec le meilleur modèle classique calculé au passage.

Le message de départ (« testez d'abord quelques circuits pour éviter de
calculer dans le vide ») reste vrai. Seulement, la réponse la plus fréquente
est « non, et voici le modèle classique qui fait mieux ». Il faut construire
dessus plutôt que le cacher : c'est rare, vérifiable et utile à quelqu'un qui
doit décider.

## Pistes, de la plus proche à la plus éloignée de la base

### A. L'étude « Go / No-Go quantique », avec le meilleur modèle livré

C'est la recommandation principale.

**Pour qui** : les équipes innovation ou « quantique » des banques, assureurs, énergéticiens et industriels. Elles ont un budget d'exploration, subissent la pression des fournisseurs de matériel, et doivent justifier en interne ce qu'elles financent.

**Quoi** : une étude courte sur leur cas d'usage (une distribution à générer : scénarios de prix, risques, défaillances). Elle livre :

1. un verdict chiffré, quantique ou non, avec la comparaison à budget égal et les intervalles de confiance ;
2. le meilleur modèle classique, prêt à l'emploi : il a de la valeur même quand le verdict est « non » ;
3. les conditions dans lesquelles le quantique deviendrait intéressant (taille, bruit, coût machine) ;
4. une réévaluation quand le matériel change, par abonnement ou à la demande.

**Pourquoi ça peut marcher** : le client paie pour une décision défendable devant sa direction, pas pour du quantique. Un « non » argumenté fait économiser plus que le prix de l'étude.

**Risques** :
- marché étroit (quelques dizaines d'équipes en Europe) ;
- activité proche du conseil, donc difficile à faire grandir ;
- concurrence des cabinets de conseil qui ont des pôles quantiques.

Ces cabinets peuvent aussi devenir des partenaires qui revendent l'outil.

**Ce qu'il manque dans le produit** :
- ~~importer des données réelles (échantillons, pas seulement une distribution exacte)~~ : fait, avec une partie de test mise de côté et un verdict mesuré dessus (15 décembre 2026) ;
- ~~un rapport d'étude exportable~~ : fait, `scripts/build_study.py` (10 décembre 2026) ;
- la réévaluation planifiée.

### B. Les benchmarks neutres

**Pour qui** : les fabricants de matériel et de logiciel quantique qui veulent des résultats crédibles, et les financeurs publics qui doivent juger des projets. En France, il existe des programmes de benchmarks applicatifs (par exemple BACQ, autour du LNE ; à vérifier avant de les contacter).

**Quoi** : le protocole de validation actuel, appliqué à leurs circuits ou machines :
- grille de configurations ;
- validation croisée ;
- références classiques à budget égal ;
- publication des données.

**Intérêt** : de la crédibilité, et des contrats ponctuels.

**Limite** : c'est plutôt un complément de A qu'une entreprise à part entière.

### C. Les modèles « inspirés du quantique » comme produit

**Constat** : ce qui gagne aujourd'hui, ce sont des modèles compacts que la bibliothèque contient déjà, à savoir les réseaux de tenseurs (MPS) et les RBM. Le marché sait déjà vendre ce discours ; des entreprises comme Multiverse Computing ont levé des fonds sur les réseaux de tenseurs.

**Quoi** : un service qui, à partir de données, livre le meilleur modèle génératif compact (classique aujourd'hui, quantique le jour où il passe devant), avec la même comparaison honnête.

**Intérêt** : un vrai produit logiciel, qui peut grandir, sans dépendre du calendrier du matériel quantique.

**Risques** :
- on s'éloigne de la base ;
- le terrain de la génération de données synthétiques est encombré ;
- il faudrait des données réelles plus grandes que 12 variables binaires, donc un gros travail technique.

### D. La niche des données quantiques

**Constat** : c'est le seul régime mesuré où le QCBM est devant, c'est-à-dire des données produites par un système quantique : mesures sur des processeurs, simulation quantique, capteurs.

**Pour qui** : les laboratoires et les fabricants de matériel qui caractérisent leurs machines.

**Limite** : le gain mesuré est modeste et l'entraînement reste le point faible. C'est un sujet de recherche avant d'être un marché.

### E. Hors startup

Ces options peuvent se combiner avec A.

- **Publier le résultat** (prépublication arXiv) : « QCBM contre références classiques fortes à budget égal, 50 problèmes et 4 à 12 qubits ».
  - Le travail est presque fait : scripts, données et figures existent.
  - C'est le moyen le plus rapide d'être pris au sérieux par les clients de A et B.
- **Ouvrir la bibliothèque** (open source) et garder l'étude et le service en payant.
- **Contrat de recherche ou thèse CIFRE** avec un industriel intéressé : un financement sans avoir à vendre.

## Ce que je ferais dans les six prochaines semaines

1. **Publier** : écrire la prépublication à partir de `VALIDATION.md` et `REGIMES.md` (2 à 3 semaines).
2. **Interroger 15 personnes**, sans rien leur vendre :
   - des responsables quantiques ou innovation dans la finance, l'assurance et l'énergie ;
   - des consultants de pôles quantiques ;
   - deux ou trois fabricants.

   Questions :
   - Comment décidez-vous aujourd'hui de lancer ou d'arrêter un projet quantique ?
   - Qui paie ces études, et combien ?
   - Un verdict « non, et voici le modèle classique » vous servirait-il ?
3. **Préparer une étude pilote** sur un cas public (par exemple des rendements d'actifs discrétisés), pour montrer à quoi ressemble le livrable de A.
4. **Décider à la fin des six semaines** :
   - si au moins 3 organisations acceptent une étude pilote, même gratuite ou à petit prix, on lance A ;
   - si les entretiens montrent qu'on attend surtout le modèle plutôt que le verdict, on s'oriente vers C ;
   - sinon, on garde la publication et la bibliothèque ouverte comme carte de visite (E).

Les montants, la taille du marché et l'intérêt des clients sont des
hypothèses : ce sont exactement ce que les entretiens doivent vérifier.
