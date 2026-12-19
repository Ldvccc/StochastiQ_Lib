# Identité visuelle

Document interne. Logo et couleurs adoptés le 19 décembre 2026.

## Logo

`logo-master.png` : le logo d'origine (2000 × 2192 px, fond transparent). Un anneau en quatre segments, une loupe sur un histogramme, deux petits carrés. Toutes les autres versions en sont tirées, sans retouche du dessin :

| Fichier | Taille | Usage |
|---|---|---|
| `site/images/logo.png` | 452 × 512 | grand format (image de partage, documents) |
| `site/images/logo-mark.png` | 85 × 96 | en-tête du site (affiché à 36 px de haut) |
| `site/favicon.png` | 64 × 64 | icône d'onglet |
| `site/apple-touch-icon.png` | 180 × 180, fond `#0a0a0a` | raccourci sur l'écran d'accueil d'un téléphone |

Le logo est détaillé : en dessous de 32 px, l'histogramme dans la loupe ne se lit plus. C'est acceptable pour un favicon. S'il faut une icône vraiment minuscule, il faudra une version simplifiée (l'anneau et la loupe seuls), à dessiner.

## Couleurs (relevées sur le logo)

| Rôle | Couleur |
|---|---|
| Émeraude vif (accent : boutons, liens, chiffres clés) | `#2cc89c` |
| Émeraude clair (survols, texte accentué) | `#5eddb6`, `#8eebcb` |
| Émeraude foncé (aplats, impression sur fond clair) | `#0f7a5c`, `#0b5844` |
| Fond du site (noir légèrement vert) | `#090b0a`, panneaux `#0f1312`, filets `#1f2a26` |
| Texte | `#f5f5f4`, secondaire `#a5afab`, discret `#76807c` |
| Alerte (verdict « Stay classical ») | `#ef4444`, inchangé |

Les variables sont en tête de `site/style.css`.

## Image de partage

`og-template.html` produit `site/og.png` (1200 × 630). Remplacer `LOGO_PATH` par le chemin absolu de `site/images/logo.png` (en `file:///…`), puis :

```powershell
& "C:\Program Files\Google\Chrome\Application\chrome.exe" --headless=new --hide-scrollbars --force-device-scale-factor=1 --window-size=1200,630 --screenshot=site\og.png file:///<chemin>/og-template.html
```

## Application et installeur

Depuis la version 0.4.0 (19 décembre 2026), l'application (`web/`) reprend la charte : `web/public/logo-mark.png` et `favicon.png` sont les fichiers du site, l'accent est `#2cc89c` (`web/src/styles/theme.css`), la série principale des graphiques `#1fae86` (même teinte, plus sombre, pour la lisibilité des graphiques sur fond sombre). L'icône de l'installeur et de la fenêtre est fabriquée à partir de `logo-master.png`, sur une tuile `#090b0a` arrondie.

## Rapports d'étude et documents clients (fond blanc)

Depuis le 19 décembre 2026, les rapports d'étude (`api/stochastiq_api/study/report.py`) et les documents clients LaTeX (`docs/client/stochastiq-brief.sty`) sont en émeraude, avec le logo (`api/stochastiq_api/study/brand.py` l'embarque en base64, pour que le HTML reste autonome). Sur fond blanc, l'émeraude vif manque de contraste : on prend des teintes plus foncées. Palette vérifiée pour les daltonismes, paire par paire :

| Rôle | Couleur | Clair (fonds) |
|---|---|---|
| Quantique, accent | `#10A37B`, foncé `#065F46` | `#D1FAE5`, `#ECFDF5` |
| Classique | `#1D4ED8` | `#DBEAFE` |
| Machines | `#C2410C` | `#FFEDD5` |

Le verdict « GO » est vert ; « NOT YET » et les autres sont neutres (gris), pour ne pas ressembler à un feu vert.

## Pas encore fait

- Les deux présentations PowerPoint (`docs/StochastiQ_investor_pitch.pptx`, `docs/client/stochastiq-product.pptx`) gardent la palette violette et marine.
- Les figures de l'article (`paper/`) gardent leurs couleurs : ce sont des figures scientifiques, à ne changer qu'avec une nouvelle version de l'article.
- Pas de version simplifiée du logo pour les très petites tailles.
