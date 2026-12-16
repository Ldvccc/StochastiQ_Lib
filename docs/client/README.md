# Documents clients (PDF)

Documents en anglais à montrer aux entreprises. Chaque PDF est compilé à partir du `.tex` du même nom.

| Fichier | Contenu |
|---|---|
| `overview.pdf` | Présentation en 3 pages : le problème, ce que fait StochastiQ, les chiffres, les offres |
| `deployment-guide.pdf` | De l'achat à la mise en production : prix, installation, activation, mises à jour trimestrielles |
| `how-the-advisor-works.pdf` | Le fonctionnement du conseiller : empreinte, voisins, liste courte, verdict, coût, validation |
| `go-no-go-study.pdf` | L'étude Go / No-Go sur les données du client, avec deux exemples réels |
| `data-security-it.pdf` | Données, sécurité et informatique : flux, stockage, rôles, étapes pour l'équipe informatique |

Le style commun est dans `stochastiq-brief.sty`.

## Compiler

```
cd docs/client
tectonic -X compile overview.tex
```

La première compilation télécharge les paquets LaTeX et prend quelques minutes.

## À garder en tête

- Les profils de machines sont simulés à partir de fiches techniques génériques.
- L'exemple 1 de `go-no-go-study` utilise des données générées.
- L'installeur, le fichier de licence signé, les mises à jour signées et la clé d'essai sont décrits comme un processus. Ils ne sont pas encore construits.
