import { useEffect, useState } from "react";
import { NavLink, Outlet, useLocation, useParams } from "react-router-dom";

import { API_URL, api } from "../api/client";
import { useAuth } from "../auth/AuthContext";
import { APP_VERSION } from "../lib/csv";
import { findArticle } from "../lib/docs";
import { CommandPalette, type PaletteItem } from "./CommandPalette";
import { BackToSite, Logo } from "./common";
import { Icon, type IconName } from "./icons";
import { LicenceBanner, LicenceProvider, questionsLabel, useLicence } from "./LicenceContext";
import { ProjectProvider, useProject } from "./ProjectContext";

/** Application de bureau (VITE_DESKTOP) : tout tourne sur le poste, sans Internet. */
export const DESKTOP = Boolean(import.meta.env.VITE_DESKTOP);

interface NavItem {
  to: string;
  label: string;
  icon: IconName;
  end?: boolean;
}

// Mode local : parcours en 3 étapes (les données, l'analyse prédite puis vérifiée, les rapports), puis outils avancés repliés.
export const LOCAL_STEPS: NavItem[] = [
  { to: "problemes", label: "Problem", icon: "problem" },
  { to: "analyse", label: "Analysis", icon: "recommendation" },
  { to: "rapports", label: "Reports", icon: "study" },
];

export const LOCAL_ADVANCED: NavItem[] = [
  { to: "entrainement", label: "Training", icon: "training" },
  { to: "mes-ansatz", label: "My ansätze", icon: "ansatz" },
  { to: "recommandation", label: "Ansatz ranking", icon: "recommendation" },
  { to: "diagnostic", label: "Diagnostic", icon: "tools" },
  { to: "materiels", label: "Hardware comparison", icon: "hardware" },
  { to: "comparateur", label: "Comparator", icon: "tools" },
  { to: "ansatz", label: "Ansatz catalogue", icon: "ansatz" },
  { to: "plateau-sterile", label: "Barren plateau", icon: "tools" },
];

/** Licence de l'installation : questions métier comptées, date de fin, édition trimestrielle. */
const LICENCE_ITEM: NavItem = { to: "licence", label: "Licence", icon: "licence" };

const PROJECT_NAV: NavItem[] = [
  { to: "", label: "Overview", icon: "home", end: true },
  { to: "problemes", label: "Problems", icon: "problem" },
  { to: "analyse", label: "Analysis", icon: "recommendation" },
  { to: "rapports", label: "Reports", icon: "study" },
  { to: "entrainement", label: "Training", icon: "training" },
  { to: "recommandation", label: "Ansatz ranking", icon: "recommendation" },
  { to: "diagnostic", label: "Diagnostic", icon: "tools" },
  { to: "comparateur", label: "Comparator", icon: "tools" },
  { to: "ansatz", label: "Ansatz", icon: "ansatz" },
  { to: "mes-ansatz", label: "My ansätze", icon: "ansatz" },
  { to: "materiels", label: "Hardware", icon: "hardware" },
  { to: "plateau-sterile", label: "Barren plateau", icon: "tools" },
  { to: "jobs", label: "Jobs and hardware", icon: "history" },
  { to: "equipe", label: "Team", icon: "team" },
  { to: "licence", label: "Licence", icon: "licence" },
];

/** Titre de l'écran courant, pour le fil d'Ariane de la barre du haut. */
const SCREEN_TITLES: Record<string, string> = {
  "": "Home",
  problemes: "Problems",
  "mes-ansatz": "My ansätze",
  entrainement: "Training",
  analyse: "Analysis",
  recommandation: "Ansatz ranking",
  rapport: "Report",
  rapports: "Reports",
  licence: "Licence",
  diagnostic: "Diagnostic",
  materiels: "Hardware comparison",
  comparateur: "Comparator",
  ansatz: "Ansatz catalogue",
  "plateau-sterile": "Barren plateau",
  jobs: "Run history",
  equipe: "Team",
  docs: "Documentation",
};

function screenTitle(pathname: string, projectId: string | undefined): string | null {
  if (!projectId) return pathname.startsWith("/projects") ? "Projects" : null;
  const rest = pathname.replace(new RegExp(`^/projects/${projectId}/?`), "");
  const [first, second] = rest.split("/");
  if (first === "docs") return findArticle(second)?.title ?? "Documentation";
  if (first === "jobs" && second) return `Run #${second}`;
  return SCREEN_TITLES[first ?? ""] ?? null;
}

function NavItemLink({ item, base, step }: { item: NavItem; base: string; step?: number }) {
  return (
    <NavLink to={item.to ? `${base}/${item.to}` : base} end={item.end} className="nav">
      {step !== undefined ? <span className="step" aria-hidden="true">{step}</span> : <Icon name={item.icon} />}
      {item.label}
    </NavLink>
  );
}

function LocalLinks({ projectId }: { projectId: number }) {
  const base = `/projects/${projectId}`;
  const { pathname } = useLocation();
  const inAdvanced = LOCAL_ADVANCED.some((item) => pathname.startsWith(`${base}/${item.to}`));
  return (
    <>
      <div className="group-label">Workspace</div>
      <NavItemLink item={{ to: "", label: "Home", icon: "home", end: true }} base={base} />
      <NavItemLink item={LICENCE_ITEM} base={base} />
      <div className="group-label">Workflow</div>
      {LOCAL_STEPS.map((item, i) => (
        <NavItemLink key={item.to} item={item} base={base} step={i + 1} />
      ))}
      <div className="group-label">Tools</div>
      <details className="nav-advanced" open={inAdvanced || undefined}>
        <summary>
          <Icon name="tools" />
          Advanced tools
          <Icon name="chevron" className="icon chev" />
        </summary>
        {LOCAL_ADVANCED.map((item) => (
          <NavLink key={item.to} to={`${base}/${item.to}`} className="nav">
            {item.label}
          </NavLink>
        ))}
      </details>
      <NavItemLink item={{ to: "jobs", label: "Run history", icon: "history" }} base={base} />
    </>
  );
}

function ProjectLinks({ projectId }: { projectId: string }) {
  const { project } = useProject();
  return (
    <>
      <div className="group-label">{project.name}</div>
      {PROJECT_NAV.map((item) => (
        <NavItemLink key={item.label} item={item} base={`/projects/${projectId}`} />
      ))}
    </>
  );
}

function Sidebar({ projectNav }: { projectNav: boolean }) {
  const { localProjectId } = useAuth();
  const { projectId } = useParams();
  const docsBase = localProjectId !== null ? `/projects/${localProjectId}` : projectId ? `/projects/${projectId}` : null;
  return (
    <nav className="sidebar" aria-label="Main navigation">
      {localProjectId !== null ? (
        <LocalLinks projectId={localProjectId} />
      ) : (
        <>
          <div className="group-label">Organisation</div>
          <NavLink to="/projects" end className="nav">
            <Icon name="projects" />
            All projects
          </NavLink>
          {projectNav && <ProjectLinks projectId={projectId!} />}
        </>
      )}
      <div className="spacer" />
      <div className="side-foot">
        {docsBase && <NavItemLink item={{ to: "docs", label: "Documentation", icon: "docs" }} base={docsBase} />}
        <BackToSite />
      </div>
    </nav>
  );
}

function TopBar({ onSearch }: { onSearch: () => void }) {
  const { user, logout, localProjectId } = useAuth();
  const { projectId } = useParams();
  const { pathname } = useLocation();
  const id = projectId ?? (localProjectId !== null ? String(localProjectId) : undefined);
  const title = screenTitle(pathname, projectId);
  const home = localProjectId !== null ? `/projects/${localProjectId}` : "/projects";
  return (
    <header className="topbar">
      <div className="brand">
        <Logo to={home} />
      </div>
      <div className="crumbs" aria-label="Location">
        <span>{localProjectId !== null ? "My workspace" : "StochastiQ"}</span>
        {title && (
          <>
            <span className="sep" aria-hidden="true">
              /
            </span>
            <strong>{title}</strong>
          </>
        )}
      </div>
      <div className="tools">
        <button type="button" className="search-trigger" onClick={onSearch} aria-label="Search screens and documentation (Ctrl+K)">
          <span className="label">
            <Icon name="search" />
            Search…
          </span>
          <span className="hint" aria-hidden="true">
            <kbd>Ctrl</kbd> <kbd>K</kbd>
          </span>
        </button>
        {id && (
          <NavLink to={`/projects/${id}/docs`} className="top-link">
            <Icon name="docs" />
            Docs
          </NavLink>
        )}
        {localProjectId === null && user && (
          <span className="top-user">
            <span className="avatar" aria-hidden="true">
              {user.name.slice(0, 1).toUpperCase()}
            </span>
            <span aria-label="Signed-in user">{user.name}</span>
            <button type="button" className="ghost" onClick={logout} aria-label="Sign out" title="Sign out">
              <Icon name="logout" />
            </button>
          </span>
        )}
      </div>
    </header>
  );
}

/** Barre d'état : moteur joignable, version, taille de la base de benchmarks. */
function StatusBar() {
  const { projectId } = useParams();
  const [engine, setEngine] = useState<{ ok: boolean; version?: string; edition?: string | null } | null>(null);
  const { licence } = useLicence();
  const [rows, setRows] = useState<number | null>(null);

  useEffect(() => {
    let alive = true;
    async function check() {
      try {
        const response = await fetch(`${API_URL}/health`);
        const body = (await response.json()) as { status?: string; version?: string; edition?: string | null };
        if (alive) setEngine({ ok: response.ok && body.status === "ok", version: body.version, edition: body.edition });
      } catch {
        if (alive) setEngine({ ok: false });
      }
    }
    void check();
    const timer = window.setInterval(() => void check(), 30_000);
    return () => {
      alive = false;
      window.clearInterval(timer);
    };
  }, []);

  useEffect(() => {
    if (!projectId) return;
    let alive = true;
    api
      .get<{ total: number }>(`/projects/${projectId}/benchmarks/summary`)
      .then((summary) => alive && setRows(summary.total))
      .catch(() => alive && setRows(null));
    return () => {
      alive = false;
    };
  }, [projectId]);

  return (
    <footer className="statusbar" aria-label="Status">
      <span className="item" role="status">
        <span className={`dot ${engine === null ? "" : engine.ok ? "ok" : "bad"}`} aria-hidden="true" />
        {engine === null ? "Connecting to the engine…" : engine.ok ? "Engine ready" : "Engine not responding"}
      </span>
      {engine?.edition && <span className="item">Edition {engine.edition}</span>}
      {rows !== null && <span className="item num">{rows.toLocaleString("en-US")} benchmark results</span>}
      {licence?.enforced && (
        <span className="item">
          {licence.licence && licence.can_compute
            ? `${licence.licence.customer} · ${questionsLabel(licence)} · until ${licence.licence.expires}`
            : "No valid licence · read only"}
        </span>
      )}
      {DESKTOP && <span className="item">Offline · your data stays on this computer</span>}
      <span className="item right num">
        StochastiQ {engine?.version ?? APP_VERSION}
        {DESKTOP ? " · Windows" : ""}
      </span>
    </footer>
  );
}

/** Écrans proposés par la recherche rapide. */
function paletteScreens(base: string | null, local: boolean): PaletteItem[] {
  if (!base) return [{ label: "All projects", to: "/projects", kind: "Screen" }];
  const items = local
    ? [{ to: "", label: "Home", icon: "home" as IconName }, LICENCE_ITEM, ...LOCAL_STEPS, ...LOCAL_ADVANCED, { to: "jobs", label: "Run history", icon: "history" as IconName }]
    : PROJECT_NAV;
  return items.map((item) => ({ label: item.label, to: item.to ? `${base}/${item.to}` : base, kind: "Screen" }));
}

function Shell({ projectNav }: { projectNav: boolean }) {
  const { localProjectId } = useAuth();
  const { projectId } = useParams();
  const [searching, setSearching] = useState(false);
  const base = projectId ? `/projects/${projectId}` : localProjectId !== null ? `/projects/${localProjectId}` : null;

  useEffect(() => {
    function onKey(event: KeyboardEvent) {
      if ((event.ctrlKey || event.metaKey) && event.key.toLowerCase() === "k") {
        event.preventDefault();
        setSearching(true);
      }
    }
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, []);

  return (
    <LicenceProvider>
      <div className="app">
        <TopBar onSearch={() => setSearching(true)} />
        <Sidebar projectNav={projectNav} />
        <main className="content">
          <div className="page">
            <LicenceBanner base={base} />
            <Outlet />
          </div>
        </main>
        <StatusBar />
        {searching && <CommandPalette screens={paletteScreens(base, localProjectId !== null)} docsBase={base} onClose={() => setSearching(false)} />}
      </div>
    </LicenceProvider>
  );
}

/** Mise en page hors projet (liste des projets). */
export function AppLayout() {
  return <Shell projectNav={false} />;
}

/** Mise en page d'un projet : charge le projet et le rôle de l'utilisateur. */
export function ProjectLayout() {
  return (
    <ProjectProvider>
      <Shell projectNav />
    </ProjectProvider>
  );
}

