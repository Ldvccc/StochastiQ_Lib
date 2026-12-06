import { Link } from "react-router-dom";

import { useProject } from "../components/ProjectContext";
import { RunsTab } from "./ProjectPage";

/** Accueil du mode local : la question posée, le parcours en 4 étapes et les derniers calculs. */
export function HomePage() {
  const { project } = useProject();
  const base = `/projects/${project.id}`;
  return (
    <>
      <h1>Le quantique vaut-il le coup pour ma distribution ?</h1>
      <p className="muted">
        StochastiQ entraîne des machines de Born quantiques (QCBM) en simulation, les compare à des méthodes classiques simples et recommande un ansatz et un
        matériel, ou dit quand le quantique ne se justifie pas. Prototype universitaire, tout tourne sur ce poste.
      </p>
      <section className="card" aria-labelledby="parcours">
        <h2 id="parcours">Parcours</h2>
        <ol className="steps">
          <li>
            <Link to={`${base}/problemes`}>Problème</Link> : choisissez une distribution de référence ou importez la vôtre en CSV.
          </li>
          <li>
            <Link to={`${base}/mes-ansatz`}>Ansatz</Link> : facultatif, ajoutez vos propres circuits (les 7 ansatz du catalogue sont toujours disponibles).
          </li>
          <li>
            <Link to={`${base}/entrainement`}>Entraînement</Link> : entraînez un ansatz sur le problème, avec ou sans bruit, et comparez-le au classique.
          </li>
          <li>
            <Link to={`${base}/recommandation`}>Recommandation</Link> : obtenez l'ansatz conseillé, le verdict quantique ou classique et un rapport imprimable.
          </li>
        </ol>
        <p className="muted">Les outils avancés (diagnostic d'expressibilité, plateau stérile, coût de transpilation) restent accessibles dans le menu.</p>
      </section>
      <section className="card" aria-labelledby="derniers-calculs">
        <h2 id="derniers-calculs">Derniers calculs</h2>
        <RunsTab projectId={project.id} />
      </section>
    </>
  );
}
