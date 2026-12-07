import { Link } from "react-router-dom";

import { api } from "../api/client";
import type { ProblemSummary } from "../api/types";
import { useProject } from "../components/ProjectContext";
import { useAsync } from "../lib/useAsync";
import { RunsTab } from "./ProjectPage";

// Nom du problème de l'étude de cas créé par scripts/seed_demo.py (même préfixe que CASE_STUDY_NAME).
const EXAMPLE_PREFIX = "Case study:";

/** Accueil du mode local : la question posée, la visite guidée de l'exemple, le parcours en 4 étapes et les derniers calculs. */
export function HomePage() {
  const { project } = useProject();
  const base = `/projects/${project.id}`;
  const problems = useAsync(() => api.get<ProblemSummary[]>(`/projects/${project.id}/problems`), [project.id]);
  const example = problems.data?.find((p) => p.name.startsWith(EXAMPLE_PREFIX));
  return (
    <>
      <h1>Is quantum worth it for my distribution?</h1>
      <p className="muted">
        StochastiQ trains quantum circuit Born machines (QCBMs) in simulation, compares them with simple classical methods and recommends an ansatz and
        hardware, or says when quantum is not justified. Research prototype: machines are simulated from generic spec sheets.
      </p>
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
        <p className="muted">The advanced tools (expressibility diagnostic, barren plateau, transpilation cost) remain available in the menu.</p>
      </section>
      <section className="card" aria-labelledby="derniers-calculs">
        <h2 id="derniers-calculs">Latest runs</h2>
        <RunsTab projectId={project.id} />
      </section>
    </>
  );
}
