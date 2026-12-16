# Pilote : proposer une étude gratuite à 2 ou 3 équipes

Objectif : obtenir 2 ou 3 jeux de données réels pour lancer l'étude Go / No-Go dessus, en échange d'un retour honnête. Ce n'est pas encore une vente : la licence par problème (15 000 € par an, voir `site/license.html`) vient après, si l'étude a servi.

> **À décider avant l'envoi.** La gratuité, le nombre d'équipes et le délai de réponse sont des propositions : ajustez-les. Les crochets `[...]` sont à remplir, rien n'y est inventé.

## Qui contacter

- Des équipes quantitatives qui modélisent une **distribution jointe de 1 à 3 variables** : risque de marché (rendements de 2 actifs), actuariat (sinistres), énergie (demande, prix), assurance paramétrique.
- De préférence des équipes qui **regardent déjà le quantique** (veille, laboratoire d'innovation, partenariat avec un constructeur). Pour elles, un « pas maintenant, voici pourquoi » chiffré a de la valeur.
- Une personne nommée, trouvée par votre réseau, l'université ou un événement. Pas d'envoi en masse.

## Ce que l'on promet, et ce que l'on ne promet pas

- On promet : un verdict mesuré sur leurs données, à taille égale, avec la vérification par 5 partages, un résumé d'une page, le rapport complet et le modèle à utiliser.
- On ne promet pas que le quantique gagne. Dans toutes nos études jusqu'ici (jusqu'à 8 qubits, y compris sur des mesures d'un vrai circuit quantique), le verdict est « pas encore ». Le dire dès le premier courriel : c'est l'argument, pas une faiblesse.
- Les données : par défaut, elles restent chez eux (licence Enterprise) ou on convient de leurs conditions avant tout envoi. Pas de données confidentielles dans la démo publique.

## Courriel (anglais)

**Objet :** A free quantum-or-classical study on one of your datasets

> Dear [first name],
>
> [One line on how you know them or why them: a talk, a paper, a shared contact.]
>
> I am building StochastiQ, a tool that answers one question for teams modelling uncertain quantities: on *your* data, would a quantum generative model beat the best classical model of the same size, today?
>
> I am looking for two or three teams to run the full study on one of their datasets, free of charge, in exchange for your honest feedback on the report.
>
> What it takes on your side:
> - one CSV file: one to three numeric variables, ideally 1,000 rows or more (column names can be anonymised);
> - a 30-minute call to read the result together.
>
> What you get:
> - a Go / No-Go verdict, measured on rows the models never saw, checked over five random splits;
> - a one-page summary, the full report, and the classical model to use if quantum does not win.
>
> To be clear from the start: so far, on every problem we tested up to 8 qubits, the answer has been "not yet". The value is knowing it, with numbers, before paying for machine time, and knowing what would change the answer.
>
> If you prefer your data to stay in-house, the study can run on your own servers with one command. Otherwise we agree on your conditions before you send anything.
>
> What the file should look like: [https://ldvccc.github.io/StochastiQ_Lib/your-data.html]
> A sample report: [https://ldvccc.github.io/StochastiQ_Lib/case-study.html]
>
> Would you have a dataset in mind? [Two or three slots for a call next week.]
>
> Best regards,
> [Name]
> [Role, affiliation]
> [Email · phone]

## Courriel (français)

**Objet :** Une étude quantique ou classique, gratuite, sur l'un de vos jeux de données

> Bonjour [prénom],
>
> [Une ligne sur le contexte : une conférence, un article, une connaissance commune.]
>
> Je développe StochastiQ, un outil qui répond à une question pour les équipes qui modélisent des grandeurs incertaines : sur *vos* données, un modèle génératif quantique ferait-il mieux, aujourd'hui, que le meilleur modèle classique de même taille ?
>
> Je cherche deux ou trois équipes pour mener l'étude complète sur l'un de leurs jeux de données, gratuitement, en échange d'un retour franc sur le rapport.
>
> De votre côté :
> - un fichier CSV : une à trois variables numériques, idéalement 1 000 lignes ou plus (les noms de colonnes peuvent être anonymisés) ;
> - un appel de 30 minutes pour lire le résultat ensemble.
>
> Ce que vous recevez :
> - un verdict Go / No-Go, mesuré sur des lignes que les modèles n'ont jamais vues, vérifié sur cinq partages aléatoires ;
> - un résumé d'une page, le rapport complet, et le modèle classique à utiliser si le quantique ne gagne pas.
>
> Pour être clair dès le départ : jusqu'ici, sur tous les problèmes testés jusqu'à 8 qubits, la réponse a été « pas encore ». L'intérêt est de le savoir, chiffres à l'appui, avant de payer du temps machine, et de savoir ce qui changerait la réponse.
>
> Si vous préférez que vos données restent chez vous, l'étude peut tourner sur vos serveurs en une commande. Sinon, nous convenons de vos conditions avant tout envoi.
>
> Le format du fichier : [https://ldvccc.github.io/StochastiQ_Lib/your-data.html]
> Un exemple de rapport : [https://ldvccc.github.io/StochastiQ_Lib/case-study.html]
>
> Auriez-vous un jeu de données en tête ? [Deux ou trois créneaux pour un appel la semaine prochaine.]
>
> Bien cordialement,
> [Nom]
> [Fonction, rattachement]
> [Courriel · téléphone]

## Relance (une seule, 7 à 10 jours après)

> Hi [first name], a short follow-up on the free study below. If the timing is wrong, a one-line "not now" is perfectly fine, and if someone else in your team works on [their topic], I would be grateful for a name.

## Quand un fichier arrive

1. Vérifier le format (une ligne par observation, 1 à 3 colonnes numériques, au plus 256 combinaisons de niveaux).
2. Lancer l'étude, avec 5 partages par défaut :
   `python scripts/build_study.py --samples <fichier>.csv --ranges="min:max;min:max" --qubits <n> --client "<équipe>" --out studies/<équipe>`
   (30 % des lignes mises de côté et 5 partages par défaut ; `--holdout` et `--splits` pour changer.)
3. Relire le résumé : le verdict, l'écart entre partages et la phrase sur les départs relancés.
4. Envoyer le résumé et le rapport, puis caler l'appel.
5. Noter le retour : ce qui a servi, ce qui manquait, et s'ils paieraient pour le suivi trimestriel.
