import { Link } from "react-router-dom";

import { api } from "../api/client";
import type { ProblemSummary } from "../api/types";
import { Icon, type IconName } from "../components/icons";
import { useProject } from "../components/ProjectContext";
import { useAsync } from "../lib/useAsync";
import { RunsTab } from "./ProjectPage";

// Nom du problème de l'étude de cas créé par scripts/seed_demo.py (même préfixe que CASE_STUDY_NAME).
const EXAMPLE_PREFIX = "Case study:";

const QUICK_ACTIONS: { to: string; icon: IconName; title: string; text: string }[] = [
  { to: "problemes", icon: "problem", title: "New problem", text: "Import a CSV or pick a reference distribution." },
  { to: "recommandation", icon: "recommendation", title: "Get a verdict", text: "Classical, simulator or hardware, in seconds." },
  { to: "entrainement", icon: "training", title: "Train a circuit", text: "Fit a circuit and compare it with classical baselines." },
  { to: "docs/first-study", icon: "docs", title: "Read the guide", text: "Your first study in five steps." },
];

/** Accueil du mode local : la question posée, les actions rapides, la visite guidée de l'exemple, le parcours et les derniers calculs. */
export function HomePage() {
  const { project } = useProject();
  const base = `/projects/${project.id}`;
  const problems = useAsync(() => api.get<ProblemSummary[]>(`/projects/${project.id}/problems`), [project.id]);
  const example = problems.data?.find((p) => p.name.startsWith(EXAMPLE_PREFIX));
  return (
    <>
      <section className="hero" aria-labelledby="accueil-titre">
        <p className="eyebrow">Quantum readiness advisor</p>
        <h1 id="accueil-titre">Is quantum worth it for my distribution?</h1>
        <p>
          StochastiQ trains quantum circuit Born machines (QCBMs) in simulation, compares them with classical models and recommends a circuit and a machine,
          or says when quantum is not justified. Machines are simulated from generic spec sheets.
        </p>
        <div className="row">
          <Link className="button" to={`${base}/recommandation`}>
            <Icon name="recommendation" />
            New recommendation
          </Link>
          <Link className="button secondary" to={`${base}/problemes`}>
            Import data
          </Link>
        </div>
      </section>

      <div className="quick-grid">
        {QUICK_ACTIONS.map((action) => (
          <Link key={action.to} className="quick-card" to={`${base}/${action.to}`}>
            <span className="icon-tile" aria-hidden="true">
              <Icon name={action.icon} />
            </span>
            <strong>{action.title}</strong>
            <span>{action.text}</span>
          </Link>
        ))}
      </div>

      {example && (
        <section className="card guided" aria-labelledby="visite">
          <h2 id="visite">Guided tour: {example.name.slice(EXAMPLE_PREFIX.length).trim()}</h2>
          <p className="muted">A worked example is ready in this workspace. Follow it in three clicks, then try your own problem.</p>
          <ol className="steps">
            <li>
              <Link to={`${base}/problemes?problem=${example.id}`}>See the problem</Link>: the target distribution and its features.
            </li>
            <li>
              <Link to={`${base}/recommandation`}>Ask for a recommendation</Link>: pick the example, add machines if you like, and read the verdict:
              classical, simulator or hardware.
            </li>
            <li>
              <Link to={`${base}/entrainement`}>Check with a real training</Link>: the recommended configuration, trained on the problem and compared with
              classical methods.
            </li>
          </ol>
        </section>
      )}

      <div className="grid-3" style={{ gridTemplateColumns: "minmax(0, 1fr) minmax(0, 1.4fr)" }}>
        <section className="card" aria-labelledby="parcours">
          <h2 id="parcours">Workflow</h2>
          <ol className="steps">
            <li>
              <Link to={`${base}/problemes`}>Problem</Link>: pick a reference distribution or import your own as CSV.
            </li>
            <li>
              <Link to={`${base}/mes-ansatz`}>Ansatz</Link>: optional, add your own circuits (the 7 catalogue ansätze are always available).
            </li>
            <li>
              <Link to={`${base}/entrainement`}>Training</Link>: train an ansatz on the problem, with or without noise, and compare it with classical methods.
            </li>
            <li>
              <Link to={`${base}/recommandation`}>Recommendation</Link>: get the recommended ansatz, the quantum or classical verdict and a printable report.
            </li>
          </ol>
          <p className="muted">
            The advanced tools (expressibility diagnostic, barren plateau, transpilation cost) are in the menu. Press <kbd>Ctrl</kbd> <kbd>K</kbd> to jump to any
            screen.
          </p>
        </section>
        <section className="card" aria-labelledby="derniers-calculs">
          <h2 id="derniers-calculs">Latest runs</h2>
          <RunsTab projectId={project.id} />
        </section>
      </div>
    </>
  );
}
