import type { ReactNode } from "react";
import { Link } from "react-router-dom";

/**
 * Documentation intégrée à l'application (écran « Documentation », recherche Ctrl+K).
 * Contenu repris de la page Docs du site (site/docs.html) et du code : chaque chiffre doit pouvoir être retrouvé dans le dépôt.
 * Base de benchmarks : data/results_grid.csv (9 184 lignes, 2 296 entraînements, 82 problèmes de 2 à 8 qubits).
 */
export interface DocContext {
  /** Préfixe des écrans du projet, par exemple /projects/3. */
  base: string;
  desktop: boolean;
}

export interface DocArticle {
  slug: string;
  group: string;
  title: string;
  summary: string;
  body: (ctx: DocContext) => ReactNode;
}

export const DOC_GROUPS = ["Get started", "Guides", "Reference", "Help"] as const;

export const DOC_ARTICLES: DocArticle[] = [
  {
    slug: "overview",
    group: "Get started",
    title: "What StochastiQ does",
    summary: "One question, three possible answers, and the numbers behind them.",
    body: ({ base }) => (
      <>
        <p className="lead">
          StochastiQ answers one question for R&amp;D teams: <strong>is a quantum model worth it for this problem?</strong>
        </p>
        <p>
          It gives one of three verdicts: <strong>stay classical</strong>, <strong>use a simulator</strong>, or <strong>go to quantum hardware</strong>. With
          the verdict come the setups to try first and what each machine would cost for a training run.
        </p>
        <p>
          It answers in two steps. The <strong>predicted verdict</strong> comes first, <strong>without running a single circuit</strong>: the advisor
          compares your problem with a database of training runs that were already measured, and reasons from the problems that look most like yours. That
          is why it takes seconds. The <strong>measured verdict</strong> follows, in a few minutes: the recommended setup is trained on your data and
          compared with strong classical models, and the result is written up as a report.
        </p>
        <h2>The workflow</h2>
        <ol className="steps">
          <li>
            <Link to={`${base}/problemes`}>Problem</Link>: pick a reference distribution or import your own data as CSV.
          </li>
          <li>
            <Link to={`${base}/analyse`}>Analysis</Link>: first the <strong>predicted verdict</strong>, in seconds, from the benchmark database; then, in a few
            minutes, the <strong>measured verdict</strong>: the recommended setup trained on your data against strong classical models, and the report (PDF).
          </li>
          <li>
            <Link to={`${base}/rapports`}>Reports</Link>: every study delivered, by business question, and the quarterly re-study.
          </li>
        </ol>
        <p>
          Training a circuit by hand, adding your own ansätze and ranking ansätze side by side are advanced tools, in the menu.
        </p>
        <h2>When it says “insufficient data”</h2>
        <p>
          If no stored problem is close enough to yours, or if the closest ones disagree too much, the advisor says so instead of guessing. At that point a
          benchmark study on your data is the only honest answer.
        </p>
      </>
    ),
  },
  {
    slug: "first-study",
    group: "Get started",
    title: "Your first study in five steps",
    summary: "From a CSV file to a PDF you can forward, in a few minutes.",
    body: ({ base, desktop }) => (
      <>
        <p className="lead">This walk-through uses your own data. To try the software first, open the guided example on the home screen.</p>
        <h2>1. Import the data</h2>
        <p>
          Open <Link to={`${base}/problemes`}>Problems</Link> and choose <em>New problem</em>. Import a CSV of probabilities or of raw samples (see{" "}
          <Link to={`${base}/docs/problems`}>Problems and data import</Link>), or pick a reference shape.
        </p>
        <h2>2. Read the pre-diagnostic, then activate the question</h2>
        <p>
          Select the problem: the <em>Pre-diagnostic</em> says, for free, how close your data is to the cases already measured and whether its size and
          number of samples suit the question. If it is worth answering, click <em>Activate this question</em>: it uses one business question of your
          licence (see <Link to={`${base}/docs/licence`}>Licence and business questions</Link>) and opens everything below, without limit.
        </p>
        <h2>3. Read the predicted verdict</h2>
        <p>
          Open <Link to={`${base}/analyse`}>Analysis</Link>, choose the problem, tick the machines you want compared, set the preference (performance or
          cost) and the tolerance, then click <em>Predict</em>. In seconds, the card says <em>stay classical</em>, <em>use a simulator</em> or{" "}
          <em>go to hardware</em>, with the recommended configuration and the performance / cost trade-off per machine. It is a prediction from the cases
          already measured: nothing has run on your data yet. Try other machines or settings as often as you like.
        </p>
        <h2>4. Verify on your data and write the report</h2>
        <p>
          Below the prediction, <em>Verify and write the report</em> trains the recommended setup on your data, compares it with strong classical models
          trained on the same data, and gives the <strong>measured verdict</strong> (GO or NOT YET). It then writes a one-page summary and a full report.{" "}
          {desktop
            ? "Each document opens in your web browser with the print dialog: choose “Save as PDF”."
            : "Each document opens in a new tab with the print dialog: choose “Save as PDF”."}{" "}
          Details in <Link to={`${base}/docs/study`}>Benchmark study</Link>.
        </p>
        <h2>5. Find it again in Reports</h2>
        <p>
          Every study is kept in <Link to={`${base}/rapports`}>Reports</Link>, by business question. Each quarter, the questions studied with an older edition
          of the engine are flagged and can be studied again in one click.
        </p>
      </>
    ),
  },
  {
    slug: "problems",
    group: "Guides",
    title: "Problems and data import",
    summary: "CSV of probabilities or raw samples, formulas, reference shapes.",
    body: ({ base }) => (
      <>
        <p className="lead">
          A problem is the probability distribution you want a model to learn, on 2 to 8 qubits. With n qubits, the distribution has 2<sup>n</sup> possible
          outcomes: 6 qubits means 64 levels, or 6 yes/no attributes.
        </p>
        <p>
          Every problem you create, whatever its source (file, formula or reference shape), belongs to a business question of your licence: see{" "}
          <Link to={`${base}/docs/licence`}>Licence and business questions</Link>. Only the examples delivered with StochastiQ are outside the licence.
        </p>
        <h2>CSV of probabilities</h2>
        <p>
          One row per state: <code>bitstring,probability</code>, the bit string with qubit n-1 on the left, the probability with a decimal point. The sum must
          equal 1 within 10<sup>-6</sup>.
        </p>
        <pre>
          <code>{"000,0.05\n001,0.10\n010,0.20\n011,0.15\n100,0.15\n101,0.20\n110,0.10\n111,0.05"}</code>
        </pre>
        <h2>CSV of raw samples</h2>
        <p>
          One column per variable, one row per sample. Each variable gets n/d qubits, so the number of qubits must be divisible by the number of variables.
          You give a <code>min:max</code> range per variable (separated by <code>;</code>) and an encoding, binary or Gray code. A sample outside its range is
          rejected.
        </p>
        <p>
          You can hold out 10 to 50% of the samples for testing. They are drawn at random, always the same for the same file, and never used for training: the
          benchmark study measures every model on them.
        </p>
        <h2>Formula</h2>
        <p>
          When your data is described by a model rather than by a file, write the law itself. Two types:
        </p>
        <ul>
          <li>
            <strong>Continuous density</strong> f(x), f(x, y) or f(x, y, z), with an interval per variable. Each variable gets n/d qubits, as for raw samples;
            each class receives the integral of f over it.
          </li>
          <li>
            <strong>Discrete law</strong> p(k), where k is the rank of the level, from 0 to 2<sup>n</sup> − 1.
          </li>
        </ul>
        <p>
          Named parameters (<code>mu=0; sigma=0.5</code>) keep the formula readable. f must be positive or zero everywhere; StochastiQ normalises it.
          Operations <code>+ − * / ^ %</code>, comparisons inside <code>where(condition, a, b)</code>, constants <code>pi</code> and <code>e</code>, and the
          functions exp, log, sqrt, abs, sin, cos, tan, arctan, sinh, cosh, tanh, erf, erfc, gamma, lgamma, beta, comb, factorial, floor, ceil, min, max.
          Templates are offered: log-normal returns, mixture of two Gaussians, correlated pair, number of defaults (binomial).
        </p>
        <pre>
          <code>{"Density, x in 0.01:4, mu=0; sigma=0.5\nexp(-(log(x) - mu)^2 / (2*sigma^2)) / x"}</code>
        </pre>
        <p>The same formula typed again, even at another size, is recognised: attach it to its business question rather than opening a new one.</p>
        <h2>Reference shapes</h2>
        <p>
          Ready-made distributions from the catalogue (for example Gaussian, two-regime, log-normal, uniform, bars-and-stripes, Ising-type), generated at the
          size you choose. Created by you, they count like your files and formulas.
        </p>
        <h2>Limits</h2>
        <ul>
          <li>At most 1 MB and 100,000 rows per file; at most 500 characters and 10 parameters per formula.</li>
          <li>2 to 8 qubits.</li>
        </ul>
        <p>
          Go to <Link to={`${base}/problemes`}>Problems</Link>.
        </p>
      </>
    ),
  },
  {
    slug: "circuits",
    group: "Guides",
    title: "Circuits (ansätze)",
    summary: "The 7 catalogue circuits, layers, and your own circuits.",
    body: ({ base }) => (
      <>
        <p className="lead">
          A quantum model here is a circuit trained so that measuring it produces samples that follow your distribution: a quantum circuit Born machine
          (QCBM). Its shape is called the <em>ansatz</em>.
        </p>
        <h2>The catalogue</h2>
        <p>
          Seven shapes are always available: BasicEntangler, StronglyEntangling, HardwareEfficient, RotationOnly, AllToAll, BrickWall and DataReuploading. Each
          can be stacked in layers; the benchmark database covers 1 to 4 layers. The <Link to={`${base}/ansatz`}>Ansatz catalogue</Link> draws each one.
        </p>
        <h2>Your own circuits</h2>
        <p>
          In <Link to={`${base}/mes-ansatz`}>My ansätze</Link>, describe a circuit by its rotations and CNOT pattern, or paste OpenQASM. No code is executed: a
          spec is validated, an OpenQASM text is parsed then checked. Your circuits can then be used in the Diagnostic, the Comparator, the Barren plateau and
          the Hardware screens.
        </p>
      </>
    ),
  },
  {
    slug: "training",
    group: "Guides",
    title: "Training a circuit",
    summary: "Losses, optimizers, noise, and the comparison with classical models.",
    body: ({ base }) => (
      <>
        <p className="lead">
          <Link to={`${base}/entrainement`}>Training</Link> fits a circuit to a problem by exact simulation and compares it with classical baselines.
        </p>
        <h2>Loss and optimizer</h2>
        <dl>
          <dt>KL</dt>
          <dd>Kullback-Leibler divergence, exact gradient. The default, and the recipe of the benchmark database (with Adam).</dd>
          <dt>MMD</dt>
          <dd>Maximum mean discrepancy with a Gaussian kernel, exact gradient.</dd>
          <dt>TVD</dt>
          <dd>Total variation distance. It is not differentiable: choose SPSA or COBYLA, not Adam.</dd>
        </dl>
        <p>Optimizers: Adam, SPSA, COBYLA.</p>
        <h2>Noise</h2>
        <p>
          You can evaluate the trained circuit under a noise profile at the end of training, on a chosen qubit layout. The result appears next to the noiseless
          one.
        </p>
        <h2>Classical baselines</h2>
        <p>
          Every training is compared with two simple classical baselines: independent marginals and a Chow-Liu tree. The verdict and the benchmark study go
          further and compare with stronger classical models that have no more parameters than the circuit: exact probability table, autoregressive model,
          tensor network, restricted Boltzmann machine.
        </p>
      </>
    ),
  },
  {
    slug: "recommendation",
    group: "Guides",
    title: "How the advisor decides",
    summary: "Fingerprint, neighbours, shortlist, verdict and trade-off.",
    body: () => (
      <>
        <p className="lead">
          The advisor is a statistical engine, not a black box: nearest neighbours over measured results, with explicit rules for ranking and for the verdict.
          Every answer comes with the neighbours and the numbers it rests on.
        </p>
        <h2>What you give it</h2>
        <dl>
          <dt>Problem</dt>
          <dd>Your distribution, imported or a reference shape.</dd>
          <dt>Machines</dt>
          <dd>The machines to compare. The noiseless simulator is always included as a reference.</dd>
          <dt>Priority</dt>
          <dd>From 0 (quality first) to 1 (cost first). It only changes which point of the trade-off is picked, never the verdict.</dd>
          <dt>Tolerance</dt>
          <dd>How much better an option must be to be worth switching to. Default 10%.</dd>
        </dl>
        <h2>The fingerprint: six numbers</h2>
        <p>
          Each distribution is summarised by its size (qubits), entropy, mean and maximum dependence between pairs of qubits (mutual information), support (share
          of outcomes that occur) and peak (probability of the most likely outcome), standardised over the database.
        </p>
        <h2>Similar problems</h2>
        <p>
          The advisor keeps the 5 closest problems; closer ones count more, with weight = 1 / (distance + 0.05). It answers “insufficient data” when the nearest
          problem is further than 2 standardised units, or when the uncertainty is above the threshold (0.05 by default).
        </p>
        <h2>The shortlist</h2>
        <p>
          First the setup with the best average rank over every problem in the database, then alternately the best setup on problems of the same size and the
          next one by average rank. Each comes with a predicted quality and its uncertainty.
        </p>
        <h2>The verdict</h2>
        <p>
          All comparisons use the TVD and the same rule: relative gain = (TVD of reference − TVD of candidate) / max(TVD of reference, 0.001).
        </p>
        <ol className="steps">
          <li>The best quantum setup, without noise, against the best classical model with no more parameters. Not better by the tolerance: stay classical.</li>
          <li>Otherwise, the best machine against the noiseless simulator. Not better by the tolerance: use a simulator.</li>
          <li>Otherwise: go to hardware, with the setup and machine picked on the trade-off.</li>
        </ol>
        <h2>Quality against cost</h2>
        <p>
          For each machine the advisor prices a full training run of the 5 best setups and keeps only the options not beaten on every count at once (the Pareto
          front). The chosen point minimises (1 − p) × scaled TVD + p × scaled cost, where p is your priority.
        </p>
        <h2>Engines</h2>
        <p>
          <strong>V0</strong> (default) reads the benchmark database as described above. <strong>V1</strong> uses a prediction model trained on the same database,
          with an uncertainty interval shown only where its coverage was checked.
        </p>
      </>
    ),
  },
  {
    slug: "study",
    group: "Guides",
    title: "Benchmark study (PDF)",
    summary: "The client deliverable: a one-page summary and a full report.",
    body: ({ desktop }) => (
      <>
        <p className="lead">
          Step 2 of the Analysis screen. The predicted verdict is checked on your data: the recommended setup is trained (exact simulation), compared with
          classical models of the same size, and the measured verdict is written up as two documents ready to forward.
        </p>
        <h2>The two documents</h2>
        <dl>
          <dt>Summary</dt>
          <dd>One page: the verdict (GO or NOT YET) and the numbers behind it.</dd>
          <dt>Full report</dt>
          <dd>
            Six sections: the data; quantum vs classical at equal size, under five error measures; quantum hardware today; where quantum is heading; the
            delivered model; method, reliability and limits.
          </dd>
        </dl>
        <p>
          On imported samples with a test share, every model is measured on the rows set aside, over five random splits. Two more files can be downloaded: the
          delivered model and the raw outputs (JSON).
        </p>
        <h2>Saving as PDF</h2>
        <ol className="steps">
          <li>
            Click <em>Summary</em> or <em>Full report</em>.{" "}
            {desktop ? "The document opens in your web browser, with the print dialog." : "The document opens in a new tab, with the print dialog."}
          </li>
          <li>Choose “Save as PDF” as the printer, paper A4.</li>
          <li>Untick “Headers and footers”: the documents print their own.</li>
        </ol>
      </>
    ),
  },
  {
    slug: "reports",
    group: "Guides",
    title: "Reports: the study archive",
    summary: "Every study kept, by business question, and the quarterly re-study.",
    body: () => (
      <>
        <p className="lead">
          Each benchmark study you build is kept in <em>Reports</em>, with its two documents and its raw outputs, exactly as they were delivered.
        </p>
        <h2>By business question</h2>
        <p>
          Studies are grouped by business question: one data set, all sizes in qubits included. For each study: the quarter, the problem and its size, the
          verdict, the engine edition, who it was prepared for and the machines compared. A verdict that differs from the previous study of the same problem
          is marked “changed”.
        </p>
        <h2>Every quarter: the re-study</h2>
        <ol className="steps">
          <li>StochastiQ sends the quarterly edition: the engine retrained on a larger database, new machines and prices. Install it over the current one.</li>
          <li>
            Open <em>Reports</em>. A banner lists the questions last studied with an older edition.
          </li>
          <li>
            Click <em>Re-study all</em>, or <em>Re-study with edition …</em> on one question. Each size is studied again with the same settings, machines and
            client name as last time. The questions are already activated: nothing more is counted.
          </li>
          <li>Compare the new verdict with the previous one, then send the new PDFs.</li>
        </ol>
        <h2>Reopening an old study</h2>
        <p>
          <em>Summary</em> and <em>Full report</em> reopen the documents as they were written: nothing is recomputed, so an old report keeps its old numbers.
          The raw outputs (<code>study.json</code>) and the delivered model can be downloaded again.
        </p>
        <h2>What is kept, and who can delete</h2>
        <ul>
          <li>A study is kept when it is built by someone who can launch runs; a viewer gets the documents but nothing is saved.</li>
          <li>Deleting a problem keeps its studies, under the problem's name.</li>
          <li>Deleting a study needs the right to manage problems, and cannot be undone: save the PDFs you deliver.</li>
        </ul>
      </>
    ),
  },
  {
    slug: "licence",
    group: "Reference",
    title: "Licence and business questions",
    summary: "What the licence counts, what happens when it ends, and how to install it.",
    body: () => (
      <>
        <p className="lead">
          StochastiQ is licensed per business question and per year. The licence is a small signed file, checked on this computer without Internet.
        </p>
        <h2>What counts</h2>
        <ul>
          <li>
            A <strong>business question</strong> is one data set and what you want to model from it, all sizes in qubits included. When you import the same
            data at another size, or refreshed data, attach the new problem to the existing question (field “Business question” of the CSV import). If you
            import the very same file under another name, StochastiQ notices and offers to attach it.
          </li>
          <li>
            <strong>Before activation</strong>, free and unlimited: import data, look at its profile and its <em>pre-diagnostic</em> (closest known cases,
            coverage of the database, size, samples per level). No verdict, no configuration.
          </li>
          <li>
            <strong>Activation</strong>: the button <em>Activate this question</em> on the problem. It uses one question of the licence until it is renewed;
            deleting the question does not free it.
          </li>
          <li>
            <strong>After activation</strong>, unlimited: recommendations and verdicts with any machines, tolerance and priority, trainings, the delivered model,
            studies, every size of the data, refreshed data, and the quarterly re-study.
          </li>
          <li>
            Every problem you create counts the same way, whatever its source: a CSV file, a formula, or a reference shape with your own settings. Only the
            examples delivered with StochastiQ, marked <em>Example</em>, are always open and never counted; so are the advanced tools on circuits.
          </li>
        </ul>
        <h2>When the licence ends</h2>
        <p>
          Calculations stop: no recommendation, training or study. Your problems and every report stay available, and the documents can still be opened and
          downloaded. A quarterly edition released after the end of the licence does not run either: renew first.
        </p>
        <h2>Installing or renewing</h2>
        <ol className="steps">
          <li>
            Open <em>Licence</em> in the sidebar.
          </li>
          <li>
            Under <em>Install a licence file</em>, choose the <code>.sqlic</code> file StochastiQ sent you.
          </li>
          <li>The new licence applies at once. A renewal starts a new count of questions.</li>
        </ol>
        <p>The status bar shows the licence holder, the questions used and the end date; a banner warns 30 days before the end.</p>
      </>
    ),
  },
  {
    slug: "tools",
    group: "Guides",
    title: "Advanced tools",
    summary: "Diagnostic, comparator, barren plateau, hardware comparison, run history.",
    body: ({ base }) => (
      <>
        <p className="lead">Tools for researchers who want to look inside a circuit before training it.</p>
        <dl>
          <dt>
            <Link to={`${base}/diagnostic`}>Diagnostic</Link>
          </dt>
          <dd>Expressibility of a circuit (its fidelity histogram against the Haar reference) and its degradation under noise.</dd>
          <dt>
            <Link to={`${base}/comparateur`}>Comparator</Link>
          </dt>
          <dd>Several circuits side by side: expressibility against gradient variance.</dd>
          <dt>
            <Link to={`${base}/plateau-sterile`}>Barren plateau</Link>
          </dt>
          <dd>How the gradient variance falls as the number of qubits grows.</dd>
          <dt>
            <Link to={`${base}/materiels`}>Hardware comparison</Link>
          </dt>
          <dd>
            Trains a circuit once without noise, then evaluates the learned parameters on each machine profile: compiled to its native gates, same noisy
            simulator, same shots and seeds. One row per machine with depth, two-qubit gates, error, stability, machine time and cost. Simulated from spec
            sheets: no real machine is contacted.
          </dd>
          <dt>
            <Link to={`${base}/jobs`}>Run history</Link>
          </dt>
          <dd>Every calculation launched in this workspace, with its parameters and results.</dd>
        </dl>
      </>
    ),
  },
  {
    slug: "metrics",
    group: "Reference",
    title: "Metrics and glossary",
    summary: "TVD, fidelity, uncertainty, Pareto front, top-k, regret.",
    body: () => (
      <dl>
        <dt>TVD</dt>
        <dd>Total variation distance between your distribution and the model's: half the sum of the absolute differences. 0 is a perfect fit. Lower is better.</dd>
        <dt>Fidelity</dt>
        <dd>Another similarity measure between the two distributions (Bhattacharyya). 1 is a perfect fit. Higher is better.</dd>
        <dt>± uncertainty</dt>
        <dd>How much the neighbouring problems disagree about the predicted TVD (weighted standard deviation). Large means: test before trusting.</dd>
        <dt>Relative gain</dt>
        <dd>By how much one option beats another, as a share of the reference's TVD. Compared with your tolerance.</dd>
        <dt>Evaluations</dt>
        <dd>Circuit executions in one training run: 200 × (2P + 1) for P parameters.</dd>
        <dt>Machine time</dt>
        <dd>Seconds of quantum processor time for one training run.</dd>
        <dt>Cost</dt>
        <dd>Euros for one training run with the profile's pricing model.</dd>
        <dt>Dominated</dt>
        <dd>Beaten on every count by another option: dropped.</dd>
        <dt>Pareto front</dt>
        <dd>The options left: more quality always costs more.</dd>
        <dt>Top-k</dt>
        <dd>In validation: how often the best setup is among the first k suggestions.</dd>
        <dt>Regret</dt>
        <dd>In validation: how much worse (in TVD) the suggestion is than the true best setup.</dd>
      </dl>
    ),
  },
  {
    slug: "costs",
    group: "Reference",
    title: "Cost model",
    summary: "How a training run is priced on each machine profile.",
    body: () => (
      <>
        <p className="lead">
          A training run is 200 optimizer iterations. With P parameters, each iteration evaluates the circuit 2P + 1 times (parameter shift), with 1,000 shots
          each.
        </p>
        <pre>
          <code>
            {"evaluations  = 200 × (2P + 1)\nmachine time = evaluations × shots × (circuit duration + per-shot overhead)\ncost         = €/second × time + €/shot × shots + €/task × evaluations"}
          </code>
        </pre>
        <div className="table-wrap">
          <table>
            <thead>
              <tr>
                <th scope="col">Profile</th>
                <th scope="col">Technology</th>
                <th scope="col">Pricing model</th>
              </tr>
            </thead>
            <tbody>
              <tr>
                <td>IBM Heron-like</td>
                <td>superconducting</td>
                <td className="num">1.60 € / second</td>
              </tr>
              <tr>
                <td>IonQ Aria-like</td>
                <td>trapped ions</td>
                <td className="num">0.03 € / shot + 0.30 € / task</td>
              </tr>
              <tr>
                <td>IQM Garnet-like</td>
                <td>superconducting</td>
                <td className="num">0.30 € / second</td>
              </tr>
              <tr>
                <td>Rigetti Ankaa-like</td>
                <td>superconducting</td>
                <td className="num">0.0009 € / shot + 0.30 € / task</td>
              </tr>
            </tbody>
          </table>
        </div>
        <p className="muted">
          Generic orders of magnitude from public spec sheets, not quotes or verified vendor prices. They show how pricing models change the ranking; a study
          uses the prices you actually pay.
        </p>
      </>
    ),
  },
  {
    slug: "database",
    group: "Reference",
    title: "The benchmark database",
    summary: "What the advisor knows, and how well it does.",
    body: () => (
      <>
        <p className="lead">
          The database holds <strong>9,184 measured results</strong>: 2,296 training runs, each scored without noise and at three noise levels.
        </p>
        <dl>
          <dt>82 problems</dt>
          <dd>
            From 2 to 8 qubits. 27 reference shapes (Gaussian, two-regime, log-normal, uniform, Ising-type, bars-and-stripes) and 55 business problems (credit,
            insurance, energy, retail, and two families from quantum systems).
          </dd>
          <dt>28 setups</dt>
          <dd>Per problem: 7 circuit shapes × 1 to 4 layers, KL loss and Adam optimizer, 200 iterations.</dd>
          <dt>4 scores</dt>
          <dd>Each setup without noise and at three noise levels (low, medium, high).</dd>
        </dl>
        <p>Nobody labels anything by hand: every number is a measured TVD at the end of training, reproducible from its seed.</p>
        <h2>How good the advisor is</h2>
        <p>
          On 50 problems it had never seen, the best setup is its first choice in 56% of cases, in its top 3 in 72% and in its top 6 in 88%. Use the shortlist,
          not only the first line: at 6 qubits and above, the first choice alone is right much less often.
        </p>
      </>
    ),
  },
  {
    slug: "limits",
    group: "Reference",
    title: "Limits",
    summary: "What the answer cannot tell you yet.",
    body: () => (
      <ul>
        <li>
          <strong>No real quantum machine.</strong> The four machines are simulated from generic spec sheets by one noise model; cross-vendor comparison is
          indicative only.
        </li>
        <li>
          <strong>Per-machine quality is estimated, not measured.</strong> For each machine, the advisor simulates its noise on the shortlisted circuits. A run on
          the real machine is the confirmation.
        </li>
        <li>
          <strong>Up to 8 qubits.</strong> Larger problems are outside the database.
        </li>
        <li>
          <strong>One training recipe in the database.</strong> KL loss and Adam, one initialisation per run.
        </li>
        <li>
          <strong>Prices are orders of magnitude</strong>, not quotes.
        </li>
      </ul>
    ),
  },
  {
    slug: "data",
    group: "Help",
    title: "Your data and privacy",
    summary: "Where your data lives, and what leaves this computer.",
    body: ({ desktop }) => (
      <>
        <p className="lead">The advisor needs only the distribution (how often each outcome occurs), not individual records.</p>
        {desktop ? (
          <>
            <h2>On this computer</h2>
            <p>
              StochastiQ runs entirely on this computer and works offline. The engine listens on <code>127.0.0.1</code> only: nobody else on the network can
              reach it.
            </p>
            <p>
              Your workspace (problems, runs, settings) is stored in <code>%LOCALAPPDATA%\StochastiQ</code>. Installing a new version over the old one keeps it;
              uninstalling does not delete it either.
            </p>
          </>
        ) : (
          <p>Your problems and runs are stored by the StochastiQ server your team uses.</p>
        )}
        <h2>Sharing results with the prediction model</h2>
        <p>
          Off by default. When a project owner turns it on, the features of the circuits and problems and the quantities measured by successful runs are added to
          the prediction model's training data. Your distributions themselves are never stored in the results database.
        </p>
      </>
    ),
  },
  {
    slug: "troubleshooting",
    group: "Help",
    title: "Shortcuts and troubleshooting",
    summary: "Keyboard shortcuts, logs, and common questions.",
    body: ({ desktop }) => (
      <>
        <h2>Keyboard shortcuts</h2>
        <dl>
          <dt>
            <kbd>Ctrl</kbd> <kbd>K</kbd>
          </dt>
          <dd>Search screens and documentation.</dd>
          <dt>
            <kbd>Esc</kbd>
          </dt>
          <dd>Close the search.</dd>
        </dl>
        <h2>Common questions</h2>
        <dl>
          <dt>The answer says “insufficient data”</dt>
          <dd>Your problem is far from everything in the database. Use a training or a benchmark study on your data.</dd>
          <dt>A training takes long</dt>
          <dd>Time grows with qubits, layers and the optimizer: at 8 qubits a deep all-to-all circuit can take several minutes.</dd>
          {desktop && (
            <>
              <dt>The study does not open</dt>
              <dd>Documents open in your default web browser. Check that one is set in Windows settings (Apps › Default apps).</dd>
              <dt>Something went wrong</dt>
              <dd>
                The log is in <code>%LOCALAPPDATA%\StochastiQ\logs\stochastiq.log</code>. Send it with a short description of what you did.
              </dd>
            </>
          )}
        </dl>
      </>
    ),
  },
];

export function findArticle(slug: string | undefined): DocArticle | undefined {
  return DOC_ARTICLES.find((a) => a.slug === slug);
}
