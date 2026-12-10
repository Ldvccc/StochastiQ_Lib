import { NavLink, Outlet, useParams } from "react-router-dom";

import { useAuth } from "../auth/AuthContext";
import { BackToSite, Logo } from "./common";
import { ProjectProvider, useProject } from "./ProjectContext";

const PROJECT_NAV = [
  { to: "", label: "Project", end: true },
  { to: "problemes", label: "Problems" },
  { to: "diagnostic", label: "Diagnostic" },
  { to: "comparateur", label: "Comparator" },
  { to: "ansatz", label: "Ansatz" },
  { to: "mes-ansatz", label: "My ansätze" },
  { to: "entrainement", label: "Training" },
  { to: "recommandation", label: "Recommendation" },
  { to: "materiels", label: "Hardware" },
  { to: "plateau-sterile", label: "Barren plateau" },
  { to: "jobs", label: "Jobs and hardware" },
  { to: "equipe", label: "Team" },
];

// Mode local : parcours guidé en 4 étapes, puis outils avancés repliés.
export const LOCAL_STEPS = [
  { to: "problemes", label: "1. Problem" },
  { to: "mes-ansatz", label: "2. Ansatz" },
  { to: "entrainement", label: "3. Training" },
  { to: "recommandation", label: "4. Recommendation" },
];

export const LOCAL_ADVANCED = [
  { to: "diagnostic", label: "Diagnostic" },
  { to: "materiels", label: "Hardware comparison" },
  { to: "comparateur", label: "Comparator" },
  { to: "ansatz", label: "Ansatz catalogue" },
  { to: "plateau-sterile", label: "Barren plateau" },
  { to: "jobs", label: "Run history" },
];

function LocalLinks({ projectId }: { projectId: number }) {
  const base = `/projects/${projectId}`;
  return (
    <>
      <NavLink to={base} end className="nav">
        Home
      </NavLink>
      {LOCAL_STEPS.map((item) => (
        <NavLink key={item.to} to={`${base}/${item.to}`} className="nav">
          {item.label}
        </NavLink>
      ))}
      <details className="nav-advanced">
        <summary>Advanced tools</summary>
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
      <nav className="sidebar" aria-label="Main navigation">
        <Logo to={`/projects/${localProjectId}`} />
        <BackToSite />
        <LocalLinks projectId={localProjectId} />
        <div className="spacer" />
      </nav>
    );
  }
  return (
    <nav className="sidebar" aria-label="Main navigation">
      <Logo />
      <BackToSite />
      <NavLink to="/projects" end className="nav">
        All projects
      </NavLink>
      {projectNav && <ProjectLinks projectId={projectId!} />}
      <div className="spacer" />
      {user && (
        <div className="project-name muted" aria-label="Signed-in user">
          {user.name}
        </div>
      )}
      <button type="button" className="secondary" onClick={logout}>
        Sign out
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
