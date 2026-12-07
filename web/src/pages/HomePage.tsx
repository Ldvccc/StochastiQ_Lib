import { Link } from "react-router-dom";

import { useProject } from "../components/ProjectContext";
import { RunsTab } from "./ProjectPage";

/** Accueil du mode local : la question posée, le parcours en 4 étapes et les derniers calculs. */
export function HomePage() {
  const { project } = useProject();
  const base = `/projects/${project.id}`;
  return (
    <>
      <h1>Is quantum worth it for my distribution?</h1>
      <p className="muted">
        StochastiQ trains quantum circuit Born machines (QCBMs) in simulation, compares them with simple classical methods and recommends an ansatz and
        hardware, or says when quantum is not justified. University prototype, everything runs on this computer.
      </p>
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
