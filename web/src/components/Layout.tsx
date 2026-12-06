import { NavLink, Outlet, useParams } from "react-router-dom";

import { useAuth } from "../auth/AuthContext";
import { Logo } from "./common";
import { ProjectProvider, useProject } from "./ProjectContext";

const PROJECT_NAV = [
  { to: "", label: "Projet", end: true },
  { to: "problemes", label: "Problèmes" },
  { to: "diagnostic", label: "Diagnostic" },
  { to: "comparateur", label: "Comparateur" },
  { to: "ansatz", label: "Ansatz" },
  { to: "mes-ansatz", label: "Mes ansatz" },
  { to: "entrainement", label: "Entraînement" },
  { to: "recommandation", label: "Recommandation" },
  { to: "materiels", label: "Matériels" },
  { to: "plateau-sterile", label: "Plateau stérile" },
  { to: "jobs", label: "Jobs et matériel" },
  { to: "equipe", label: "Équipe" },
];

// Mode local : parcours guidé en 4 étapes, puis outils avancés repliés.
export const LOCAL_STEPS = [
  { to: "problemes", label: "1. Problème" },
  { to: "mes-ansatz", label: "2. Ansatz" },
  { to: "entrainement", label: "3. Entraînement" },
  { to: "recommandation", label: "4. Recommandation" },
];

export const LOCAL_ADVANCED = [
  { to: "diagnostic", label: "Diagnostic" },
  { to: "materiels", label: "Comparaison de matériels" },
  { to: "comparateur", label: "Comparateur" },
  { to: "ansatz", label: "Catalogue des ansatz" },
  { to: "plateau-sterile", label: "Plateau stérile" },
  { to: "jobs", label: "Historique des calculs" },
];

function LocalLinks({ projectId }: { projectId: number }) {
  const base = `/projects/${projectId}`;
  return (
    <>
      <NavLink to={base} end className="nav">
        Accueil
      </NavLink>
      {LOCAL_STEPS.map((item) => (
        <NavLink key={item.to} to={`${base}/${item.to}`} className="nav">
          {item.label}
        </NavLink>
      ))}
      <details className="nav-advanced">
        <summary>Outils avancés</summary>
        {LOCAL_ADVANCED.map((item) => (
          <NavLink key={item.to} to={`${base}/${item.to}`} className="nav">
            {item.label}
          </NavLink>
        ))}
      </details>
    </>
  );
}

function Sidebar({ projectNav }: { projectNav: boolean }) {
  const { user, logout, localProjectId } = useAuth();
  const { projectId } = useParams();
  if (localProjectId !== null) {
    return (
      <nav className="sidebar" aria-label="Navigation principale">
        <Logo to={`/projects/${localProjectId}`} />
        <LocalLinks projectId={localProjectId} />
        <div className="spacer" />
      </nav>
    );
  }
  return (
    <nav className="sidebar" aria-label="Navigation principale">
      <Logo />
      <NavLink to="/projects" end className="nav">
        Tous les projets
      </NavLink>
      {projectNav && <ProjectLinks projectId={projectId!} />}
      <div className="spacer" />
      {user && (
        <div className="project-name muted" aria-label="Utilisateur connecté">
          {user.name}
        </div>
      )}
      <button type="button" className="secondary" onClick={logout}>
        Se déconnecter
      </button>
    </nav>
  );
}

function ProjectLinks({ projectId }: { projectId: string }) {
  const { project } = useProject();
  return (
    <>
      <div className="project-name muted">{project.name}</div>
      {PROJECT_NAV.map((item) => (
        <NavLink
          key={item.label}
          to={`/projects/${projectId}${item.to ? `/${item.to}` : ""}`}
          end={item.end}
          className="nav"
        >
          {item.label}
        </NavLink>
      ))}
    </>
  );
}

/** Mise en page hors projet (liste des projets). */
export function AppLayout() {
  return (
    <div className="app">
      <Sidebar projectNav={false} />
      <main className="content">
        <Outlet />
      </main>
    </div>
  );
}

/** Mise en page d'un projet : charge le projet et le rôle de l'utilisateur. */
export function ProjectLayout() {
  return (
    <ProjectProvider>
      <div className="app">
        <Sidebar projectNav />
        <main className="content">
          <Outlet />
        </main>
      </div>
    </ProjectProvider>
  );
}
