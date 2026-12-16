# Licence installée chez le client : l'idée

Décision du 16 décembre 2026 : StochastiQ ne sera pas une application web hébergée. Toute licence payante est un **logiciel installé chez le client et activé par une licence**, à la manière des logiciels de supervision industrielle (SCADA).

> **État actuel.** Ce que nous avons est un **prototype fonctionnel** : bibliothèque, API, application web locale, image Docker, étude Go / No-Go. Rien de ce qui suit (installeur, licence, mises à jour signées) n'existe encore. Le produit sera refait proprement plus tard ; ce document fixe l'idée, pas l'implémentation.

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

## Ce qu'il faudra construire (version propre, plus tard)

- **Installeur Windows** : Python embarqué, moteur, API et interface compilée, un seul programme d'installation. Image Docker pour les serveurs (une existe déjà pour le prototype).
- **Licence** : un petit format signé (par exemple avec une signature Ed25519), une vérification hors ligne dans l'API, un écran d'activation dans l'application, la limite du nombre de questions métier.
- **Mises à jour trimestrielles** : un fichier signé qui contient le modèle entraîné et les fiches des machines, **jamais la base de benchmarks brute** (elle n'est ni vendue ni partagée).
- **De notre côté** : un petit outil pour générer et signer les licences, et un registre des clients et des dates de fin.

## Points d'attention

- **Ce qui se vend.** La bibliothèque est libre (MIT) ; ce qui a de la valeur, c'est l'IA entraînée, ses mises à jour et le support. La licence protège surtout ces mises à jour.
- **Copie.** Une clé vérifiée hors ligne peut être contournée par quelqu'un de déterminé. Les grands comptes respectent leurs licences ; les mises à jour signées et le contrat comptent plus que la protection technique.
- **Support.** Chaque installation est un peu différente (Windows ou Linux, proxy, versions). Des installeurs testés et une procédure d'installation écrite limitent le coût.
- **Essai.** Sans application web, il faut que l'essai soit simple : la démo du site, puis une clé de 30 jours sur un portable.

## Ce qui a été mis à jour sur le site

Page Licence (cartes, section « How the license works », mention du prototype), accueil, page « How it works », démo, page Contact et version chinoise : il n'y est plus question d'application web hébergée.
