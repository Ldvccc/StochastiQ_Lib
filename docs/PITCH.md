# Pitch investisseurs : 5 minutes, avec démo

Préparé le 10 décembre 2026, revu le même jour ; mis à jour le 16 décembre 2026 après les études sur échantillons (`studies/sample-size/`, `studies/quantum-circuit-6/`). Pitch en anglais, pour des
investisseurs non spécialistes. Les supports :

- les diapositives : `docs/StochastiQ_investor_pitch.pptx` (le texte du script est dans les notes de chaque diapositive) ;
- la démo : la synthèse `studies/sample-lognormal-6/summary.pdf` et le rapport complet `studies/sample-lognormal-6/report.pdf` de l’étude d’exemple, montrés tels quels et non générés en direct.

**L'identité : le benchmark neutre des modèles quantiques.** StochastiQ
compare le quantique aux meilleures méthodes classiques sur les données du
client. **La valeur pour l'entreprise : des décisions.** De ce benchmark sort,
pour chaque cas d'usage, une décision (financer, préparer ou écarter), le
modèle à utiliser aujourd'hui et le signal du moment où il faut basculer :
une feuille de route quantique.
Le ton est constructif, on ne cite aucun montant en euros, et on ne s'attache
pas aux configurations implémentées aujourd'hui : l'espace des configurations
grandit à chaque nouveau circuit et à chaque nouvelle machine, et c'est un
argument pour nous, car le moteur apprend de chaque étude.

Tous les chiffres viennent du rapport, de la validation (`docs/VALIDATION.md`)
ou de l'exploration des régimes (`docs/REGIMES.md`). Aucun chiffre sur les
entreprises (durées, budgets, tailles d'équipe) n'est avancé : s'il en arrive
de vrais entretiens, ils renforceront la diapositive 3. Les passages entre
crochets sont à compléter par l'équipe.

## Le fil en une phrase

> We are the neutral benchmark for quantum models: we test quantum against
> the best classical methods on a company's data, and turn the results into
> decisions.

## Déroulé (5 min)

| Temps | Partie | À l'écran |
|---|---|---|
| 0:00 – 0:25 | Accroche | diapositive 1 |
| 0:25 – 0:45 | Les enjeux (Anthropic, sécurité, entreprises) | diapositive 2 |
| 0:45 – 1:20 | Le défi | diapositive 3 |
| 1:20 – 1:50 | Comment ça marche : benchmark, puis décision | diapositive 4 |
| 1:50 – 3:15 | **Démo** | le PDF, pages 1, 3 et 4 (diapositive 5 en secours) |
| 3:15 – 3:50 | Pourquoi nous croire | diapositive 6 |
| 3:50 – 4:30 | Clients et offre | diapositive 7 |
| 4:30 – 5:00 | Ce qu'on demande, contact et phrase de fin | diapositive 8 (contact, deux QR codes) |

## Script (en anglais)

### 1. Accroche (0:00 – 0:25)

> Banks, insurers and industrial groups have launched quantum programmes.
> They have ideas, partners, sometimes a team.
> What they lack is a neutral benchmark: a way to measure, on their own
> problems, where quantum stands against the best classical methods, and to
> decide what to do.
>
> We are StochastiQ: the neutral benchmark for quantum models.

### 2. Les enjeux (0:25 – 0:45)

> Why does quantum matter now? Three signals from the last few weeks. On
> November 30, Anthropic published a new theoretical quantum algorithm,
> found with the help of one of its Claude models: no immediate threat, but
> a clear sign that AI now speeds up quantum research. On December 3,
> Amazon, Apple, Google, Microsoft, OpenAI, Anthropic and others urged
> organisations to move to quantum-safe encryption as soon as possible. And
> McKinsey counts more than 300 companies with dedicated quantum efforts,
> with first movers going from pilots to real workflows. So the question is
> no longer “if”, but “where” and “when”.

*Sources, à garder en tête si on demande : CNBC (1er et 3 décembre 2026),
Quantum Computing Report (30 novembre 2026), McKinsey Quantum Technology
Monitor 2026. Le rôle exact de Claude est décrit « helped discover » par
CNBC et « discovered by » par Quantum Computing Report : dire « with the
help of », sans aller plus loin. La découverte est théorique : aucun
chiffrement actuel n'est cassé.*

### 3. Le défi (0:45 – 1:20)

> After AI, quantum is the next technology shift. And as with AI, the
> winners will not be the companies that try everything, but those who know
> first where it pays off.
>
> That is hard. Take one use case: generating realistic scenarios of prices
> or risks. Quantum computers can learn to do that. But there is a huge space
> of ways to set up a quantum model, and it grows with every new circuit
> design and every new machine. Each attempt on real hardware takes hours of
> machine time, and most setups lead nowhere. Meanwhile, the board wants a
> roadmap: what to fund, what to prepare, what to drop. And the only
> benchmarks they get come from vendors, each measuring its own machine.

### 4. Comment ça marche : benchmark, puis décision (1:20 – 1:50)

> How does it work? We benchmark. For each use case, we test quantum
> circuits, training methods and machines against the best classical models
> of the same size, on the company's own data and on its own computers.
> Every result goes into a database that grows with each study.
>
> From that benchmark, the company gets four things: a decision per use
> case, fund, prepare or drop; the best model to use today; a quantum setup
> ready in simulation; and a signal when the use case turns quantum. Put
> together, that is a quantum roadmap the innovation team can defend in
> front of its board. Let me show you one benchmark study.

### 5. Démo (1:50 – 3:15)

*Ouvrir le PDF, page 1.*

> This is a real benchmark study, produced by our engine in under a minute on a
> laptop. The data: skewed financial returns, the kind of shape a risk team
> works with.
>
> First, the engine picked the best quantum setup and predicted its accuracy
> before any training: 2.2% error predicted, 2.3% measured. That is what
> replaces trial and error.
>
> The decision for this use case: **not yet**. At this size, a classical
> model is still ahead, so the company uses it now, and it is delivered with
> the study.

*Page 3, le tableau des machines.*

> On today's machines, noise would cost the quantum model accuracy. So the
> quantum setup is kept ready in simulation, and the company saves hours of
> machine time per attempt.

*Page 4, les deux graphiques.*

> And here is the forward-looking part. On data that come from quantum
> systems, when their distribution is known exactly, the quantum model
> already leads. For this use case, the decision
> is clear: use the classical model now, keep the quantum setup ready, and
> get a signal when it tips.

### 6. Pourquoi nous croire (3:15 – 3:50)

> Why trust us? We tested our engine on 50 problems it had never seen,
> against an exhaustive search: 6,300 training runs. In 88% of cases, the
> best setup is among its first six suggestions. And we check ourselves: on
> a client's raw data, every model is judged on samples it never saw, five
> times over with different random splits, so a lucky draw cannot decide.
> We also mapped where quantum already leads: on data from quantum systems,
> known exactly, it beats classical models of the same size by 13 to 33%.
> And the engine learns: every study enriches our
> benchmark database, so the more circuits and machines appear, the more it
> is worth. Finally, we are neutral: we sell no machine time.

### 7. Clients et offre (3:50 – 4:30)

> Who do we serve? Innovation and quantum teams in finance, insurance, energy
> and industry. We start with a benchmark study on one use case, as a pilot,
> then a roadmap across their use cases, then a re-evaluation subscription,
> because the answer moves every time the hardware improves. Hardware vendors
> are a second market: they need neutral benchmarks of their machines.
> Consulting firms are natural partners to bring us in.
>
> We started in the field: three tech events in Shanghai this autumn. What we
> heard everywhere: “show us which use cases are ready”. That is exactly what
> we deliver.

### 8. Ce qu'on demande, contact et fin (4:30 – 5:00)

*Diapositive 8 : « Let's benchmark your first use case », StochastiQ.quantum.fr et deux QR codes (site et LinkedIn). La demande se dit à l'oral, elle n'est pas écrite sur la diapositive.*

> Our next step: [three pilot studies on real client data in the next three
> months]. We're looking for [introductions to innovation teams in banks,
> insurers and industry / an incubator place / support]. If you want to see
> a benchmark on a real use case, scan the QR codes: our website,
> StochastiQ.quantum.fr, and our LinkedIn page.
>
> Quantum will matter. We benchmark it on real problems, and we'll tell each
> client the moment it pays off on theirs. Thank you.

## Questions probables

- **« What exactly does the company take away? »** For each use case: a
  decision (fund, prepare or drop) with the evidence behind it, the best
  model to use now, a quantum setup ready in simulation, and the conditions
  that would change the decision. A roadmap study does this across all the
  use cases the team is considering.
- **« Does quantum actually win anywhere? »** In one case today: when the
  distribution produced by a quantum system is known exactly, the quantum
  model beats classical models of the same size by 13 to 33% in our tests.
  When there are only samples, as with a client's data, we have not yet
  found a case at today's sizes where it wins, not even on measurements of a
  quantum circuit: a simple histogram of the samples is hard to beat, and
  training the quantum model is the bottleneck. On market-like data, quantum
  ties with the best classical model of the same size at best. Knowing which
  case you are in, before paying for machine time, is the point.
- **« Your studies all say "not yet". Can it ever say yes? »** Yes: the rule
  is the same both ways. Quantum gets a "go" as soon as it beats the best
  classical model of the same size by the client's tolerance (10% by
  default) on data no model saw, across five random splits. No model gets a
  free pass, including ours: when we fed the engine measurements of a
  quantum circuit, it still answered "not yet", and it was right.
- **« Isn't your engine limited to the setups you've implemented? »** Today
  it covers seven circuit families, several training methods and four
  machine profiles. The space grows with every new circuit and machine, and
  so does our database: every study adds results, which is our moat.
- **« Why can't a consulting firm do this? »** They could, by hand, in weeks.
  Our engine and benchmark database do it in minutes, with a published
  validation. Consulting firms are partners who can resell the study.
- **« How big is the market? »** Narrow at first: a few dozen quantum and
  innovation teams in Europe, plus Asia. The interviews planned in
  `docs/PISTES.md` are there to measure it. [Ajouter les chiffres si vous en avez.]
- **« How do you make money? »** A benchmark study as a pilot, then a
  roadmap across the company's use cases, then a subscription for
  re-evaluations; and neutral benchmarks for hardware vendors. [Prix à donner seulement si on le demande.]
- **« Is it real client data? »** Not yet: the demo runs on a public
  reference distribution. The engine already takes a client's raw data (one
  row per observation), sets part of it aside to test every model on data
  it never saw, and can run entirely on the client's machine, so the data
  never leave it.

## Liste pour demain

- [ ] Le PDF ouvert hors ligne, sur les pages 1, 3 et 4, et une copie sur clé USB avec le `.pptx`.
- [ ] Les crochets complétés dans les diapositives 1 et 8 et dans les notes.
- [ ] Les QR codes de la diapositive 8 (images aussi dans `docs/qr/`) : le site, https://ldvccc.github.io/StochastiQ_Lib/ (vérifier qu'il répond une fois Pages activé), et LinkedIn, https://www.linkedin.com/company/147031830/. Les scanner avec un téléphone avant le pitch.
- [ ] Le pitch chronométré deux fois à voix haute : viser 4:45.
- [ ] Ne pas lancer le script en direct ; dire « produced in under a minute ».
