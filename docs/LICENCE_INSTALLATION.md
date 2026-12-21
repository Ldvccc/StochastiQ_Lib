# Licence installée chez le client : l'idée

Décision du 16 décembre 2026 : StochastiQ ne sera pas une application web hébergée. Toute licence payante est un **logiciel installé chez le client et activé par une licence**, à la manière des logiciels de supervision industrielle (SCADA).

> **État actuel (19 décembre 2026).** Prototype fonctionnel. **Existe** : l'installeur Windows (non signé), la licence signée vérifiée hors ligne, le comptage des questions métier, l'édition trimestrielle du moteur et la veille (réétude des questions dans l'écran *Reports*). **N'existe pas encore** : le paquet de mise à jour signé (une nouvelle édition arrive aujourd'hui par un nouvel installeur), la signature de code de l'installeur, la clé d'essai en libre téléchargement. Voir « Ce qui est construit » plus bas.

## Pourquoi pas une application web

- **Les données ne sortent pas.** Banques, assureurs et industriels ont souvent l'interdiction d'envoyer leurs données chez un prestataire hébergé, surtout une jeune entreprise. Installé chez eux, le problème disparaît.
- **Moins de freins à l'achat.** Pas de revue de sécurité d'un service en ligne, pas de questions sur l'hébergement ni sur la protection des données de nos clients.
- **Plus léger pour une petite équipe.** Pas de serveurs à faire tourner, pas d'astreinte, pas de responsabilité sur les données des clients.
- **Une seule licence.** Plus besoin de distinguer des offres selon l'endroit où le logiciel tourne : on ne compte que les questions métier, avec un plafond.

## Le parcours du client

1. **Achat.** Le client reçoit un **fichier de licence** : nom de l'entreprise, nombre de questions métier, date de fin, signés par nous.
2. **Téléchargement.** Un installeur Windows (`StochastiQ-Setup.exe`) ou une image Docker pour les serveurs Linux. La version d'essai peut être en accès libre, la version payante par un lien envoyé au client.
3. **Installation.** En général sur un serveur interne : toute l'équipe ouvre l'application dans son navigateur, sur le réseau de l'entreprise. Pour un essai, un seul PC suffit.
4. **Activation.** Au premier lancement, le client charge son fichier de licence. Le logiciel vérifie la signature **hors ligne** : pas besoin d'Internet, ce qui est indispensable pour les serveurs coupés du réseau.
5. **Utilisation.** Import des données, recommandation, entraînement à taille égale, export de l'étude. Le logiciel limite le nombre de questions métier à ce que prévoit la licence.
6. **Mise à jour chaque trimestre.** Un paquet signé apporte l'IA réentraînée, les nouvelles machines et les nouveaux prix. Il ne s'installe qu'avec une licence valide. Le logiciel relance les études et signale les verdicts qui changent : c'est la veille trimestrielle, sans que nous voyions jamais les données.
7. **Renouvellement.** Un nouveau fichier de licence avec une nouvelle date de fin. Sans renouvellement, le client garde ses rapports, mais ne lance plus d'études et ne reçoit plus les mises à jour.

**Pas de lanceur séparé.** Un lanceur sert à gérer plusieurs applications ; pour une seule, il ajoute un logiciel de plus à faire valider par l'informatique du client. L'application signale elle-même qu'une mise à jour existe.

## La licence

Une seule licence payante, plus la bibliothèque gratuite :

| | Contenu |
|---|---|
| Gratuit | bibliothèque libre (MIT) et démo du site ; pas d'installeur |
| Licence StochastiQ | **15 000 € d'activation, une fois** (installation, licence, formation), puis **5 000 € par question métier et par an** (étude, mises à jour trimestrielles, veille, support), **50 000 € par an au plus** (illimité à partir de 10 questions, toutes équipes et tous sites) |
| Essai | clé de 30 jours, sur un portable |

**Activation une fois, puis un prix annuel.** Comme pour les logiciels SCADA, on paie la mise en place une fois. Mais la valeur est dans les mises à jour : sans elles, le logiciel vieillit en un trimestre. Le prix par question est donc annuel, et sans renouvellement le logiciel ne lance plus d'études.

## Ce qui est construit (19 décembre 2026)

| Règle | Dans l'application |
|---|---|
| Fichier de licence signé | JSON `stochastiq-licence/1` signé Ed25519 ; la clé publique est dans `api/stochastiq_api/licensing.py`, la clé privée et l'outil d'émission dans `licensing/`, **hors du dépôt** (`.git/info/exclude`). Écran *Licence* : chargement du fichier `.sqlic`, vérification hors ligne. Une licence modifiée ou signée par une autre clé est refusée |
| Licence obligatoire | Dans l'application installée (`ENV=desktop`) et en production (`ENV=prod` ou `production`), sauf démo publique. Facultative en développement et dans les tests (`LICENCE_REQUIRED` pour forcer) |
| Question métier | Un jeu de données, toutes tailles comprises (table `questions`). Un problème importé crée sa question, ou se rattache à une question existante (variante d'une autre taille) |
| Avant activation | Gratuit et illimité : import, profil des données, **pré-diagnostic** (cas les plus proches de la base, couverture, taille, échantillons par niveau). Ni verdict ni configuration : la valeur vendue reste fermée |
| Activation | Bouton « Activate this question » dans la fiche du problème, avec confirmation. La question compte pour toute la durée de la licence (table `question_uses`, `activated_at`) ; la supprimer ne libère pas la place. Licence pleine : refus qui le dit |
| Après activation | Illimité sur ces données : recommandation avec n'importe quelles machines, priorité et tolérance, entraînements, études, toutes les tailles, données rafraîchies, réétude trimestrielle. Ferme la faille de la recommandation illimitée, sans obliger le client à attendre |
| Doublons | Empreinte des données (`problems.data_hash`) : le même fichier réimporté sous un autre nom est repéré, et l'écran propose de le rattacher à sa question. Contournable en modifiant les données ; c'est un garde-fou, pas une protection |
| Exemples | Seuls les exemples **livrés** (deux distributions installées au premier lancement, colonne `problems.example`) sont toujours ouverts et ne comptent jamais. Toute distribution créée par le client compte, qu'elle vienne d'un CSV, d'une formule ou d'une forme de référence : sinon, décrire ses données par une forme toute faite donnerait le verdict sans licence |
| Renouvellement | Un nouveau fichier (nouveau numéro) : le compteur repart de zéro |
| Fin de licence | Lecture seule : plus de calcul (runs, recommandation, étude), mais problèmes et rapports consultables et téléchargeables. Bandeau 30 jours avant la fin |
| Édition trimestrielle | `data/edition.json` (par exemple `2026-Q4`), livré avec l'application ; affiché dans la barre d'état, noté dans chaque étude et dans le rapport. Une édition sortie après la fin de la licence ne lance pas de calcul |
| Veille | Écran *Reports* : les questions étudiées avec une édition plus ancienne sont signalées ; « Re-study » refait l'étude de chaque taille avec les mêmes réglages, machines et client |

Émettre une licence (interne) :

```powershell
.venv\Scripts\python licensing\issue_licence.py --customer "ACME Bank" --questions 3 --months 12
.venv\Scripts\python licensing\issue_licence.py --customer "ACME Bank" --trial      # 1 question, 30 jours
```

**La clé privée** (`licensing/keys/`) doit être sauvegardée hors de ce PC. La perdre oblige à publier une nouvelle version avec une nouvelle clé publique et à réémettre toutes les licences.

## Ce qu'il faudra construire (version propre, plus tard)

- **Installeur Windows** : Python embarqué, moteur, API et interface compilée, un seul programme d'installation. Image Docker pour les serveurs (une existe déjà pour le prototype).
- **Licence** : fait (voir plus haut). Reste : lier la licence à une machine si on le veut, et une procédure de récupération si un client perd son fichier.
- **Mises à jour trimestrielles** : un fichier signé qui contient le modèle entraîné, les fiches des machines et `edition.json`, **jamais la base de benchmarks brute** (elle n'est ni vendue ni partagée). Aujourd'hui, une nouvelle édition arrive par un nouvel installeur ; l'édition et la veille sont déjà en place.
- **De notre côté** : un petit outil pour générer et signer les licences, et un registre des clients et des dates de fin.

## Points d'attention

- **Ce qui se vend.** La bibliothèque est libre (MIT) ; ce qui a de la valeur, c'est l'IA entraînée, ses mises à jour et le support. La licence protège surtout ces mises à jour.
- **Copie.** Une clé vérifiée hors ligne peut être contournée par quelqu'un de déterminé. Les grands comptes respectent leurs licences ; les mises à jour signées et le contrat comptent plus que la protection technique.
- **Support.** Chaque installation est un peu différente (Windows ou Linux, proxy, versions). Des installeurs testés et une procédure d'installation écrite limitent le coût.
- **Essai.** Sans application web, il faut que l'essai soit simple : la démo du site, puis une clé de 30 jours sur un portable.

## Ce qui a été mis à jour sur le site

Page Licence (cartes, section « How the license works », mention du prototype), accueil, page « How it works », démo, page Contact et version chinoise : il n'y est plus question d'application web hébergée.
