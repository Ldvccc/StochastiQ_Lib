import { fireEvent, render, screen, within } from "@testing-library/react";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { afterEach, describe, expect, it, vi } from "vitest";

import { AuthProvider } from "../auth/AuthContext";
import { ProjectLayout } from "../components/Layout";
import { RequireAuth } from "../pages/AuthPages";
import { ProjectPage } from "../pages/ProjectPage";

function json(status: number, body: unknown) {
  return Promise.resolve(new Response(JSON.stringify(body), { status, headers: { "Content-Type": "application/json" } }));
}

const USER = { id: 1, email: "local@stochastiq.invalid", name: "Utilisateur local", created_at: "2026-01-01T00:00:00" };
const PROJECT = {
  id: 3,
  name: "Mon espace",
  slug: "espace-local",
  description: "",
  share_results: true,
  created_by: 1,
  created_at: "2026-01-01T00:00:00",
  role: "owner",
};

function renderApp(fetchMock: (url: string) => Promise<Response>) {
  vi.stubGlobal("fetch", vi.fn(fetchMock));
  return render(
    <MemoryRouter initialEntries={["/projects/3"]} future={{ v7_startTransition: true, v7_relativeSplatPath: true }}>
      <AuthProvider tryLocal>
        <Routes>
          <Route path="/login" element={<p>Page de connexion</p>} />
          <Route
            path="/projects/:projectId"
            element={
              <RequireAuth>
                <ProjectLayout />
              </RequireAuth>
            }
          >
            <Route index element={<ProjectPage />} />
          </Route>
        </Routes>
      </AuthProvider>
    </MemoryRouter>,
  );
}

afterEach(() => vi.unstubAllGlobals());

describe("mode local", () => {
  it("ouvre le projet unique sans connexion, avec le parcours guidé et sans écrans d'équipe", async () => {
    renderApp((url) => {
      if (url.endsWith("/local/session")) return json(200, { access_token: "jeton-local", project_id: 3, user: USER });
      if (url.endsWith("/projects/3")) return json(200, PROJECT);
      if (url.endsWith("/roles")) return json(404, {});
      if (url.includes("/runs")) return json(200, { items: [], total: 0 });
      return json(404, {});
    });
    expect(await screen.findByRole("heading", { name: "Is quantum worth it for my distribution?" })).toBeInTheDocument();
    const nav = screen.getByRole("navigation", { name: "Main navigation" });
    for (const label of ["Problem", "Ansatz", "Training", "Recommendation", "Advanced tools", "Documentation"]) {
      expect(within(nav).getByText(label)).toBeInTheDocument();
    }
    expect(within(nav).getByRole("link", { name: /Back to site/ })).toHaveAttribute("href", "http://localhost:5176/");
    expect(within(nav).queryByText("Team")).not.toBeInTheDocument();
    expect(within(nav).queryByText("All projects")).not.toBeInTheDocument();
    expect(within(nav).queryByRole("button", { name: "Sign out" })).not.toBeInTheDocument();
    expect(sessionStorage.getItem("stochastiq.token")).toBe("jeton-local");
  });

  it("propose la visite guidée quand l'exemple de démonstration est présent", async () => {
    const example = { id: 7, name: "Case study: asset returns, log-normal (6 variables)", n_qubits: 6, origin: "reference", created_at: "2026-01-01T00:00:00" };
    renderApp((url) => {
      if (url.endsWith("/local/session")) return json(200, { access_token: "jeton-local", project_id: 3, user: USER });
      if (url.endsWith("/projects/3")) return json(200, PROJECT);
      if (url.endsWith("/projects/3/problems")) return json(200, [example]);
      if (url.includes("/runs")) return json(200, { items: [], total: 0 });
      return json(404, {});
    });
    const tour = await screen.findByRole("heading", { name: "Guided tour: asset returns, log-normal (6 variables)" });
    expect(within(tour.closest("section")!).getByRole("link", { name: "See the problem" })).toHaveAttribute("href", "/projects/3/problemes?problem=7");
  });

  it("n'affiche pas de visite guidée sans exemple", async () => {
    renderApp((url) => {
      if (url.endsWith("/local/session")) return json(200, { access_token: "jeton-local", project_id: 3, user: USER });
      if (url.endsWith("/projects/3")) return json(200, PROJECT);
      if (url.endsWith("/projects/3/problems")) return json(200, []);
      if (url.includes("/runs")) return json(200, { items: [], total: 0 });
      return json(404, {});
    });
    expect(await screen.findByRole("heading", { name: "Workflow" })).toBeInTheDocument();
    expect(screen.queryByRole("heading", { name: /Guided tour/ })).not.toBeInTheDocument();
  });

  it("recherche rapide (Ctrl+K) : écrans et documentation ; barre d'état avec le moteur et la base", async () => {
    renderApp((url) => {
      if (url.endsWith("/local/session")) return json(200, { access_token: "jeton-local", project_id: 3, user: USER });
      if (url.endsWith("/projects/3")) return json(200, PROJECT);
      if (url.endsWith("/health")) return json(200, { status: "ok", version: "9.9.9" });
      if (url.endsWith("/benchmarks/summary")) return json(200, { total: 9184, by_mode_source: [] });
      if (url.includes("/runs")) return json(200, { items: [], total: 0 });
      return json(404, {});
    });
    await screen.findByRole("heading", { name: "Is quantum worth it for my distribution?" });
    const status = screen.getByRole("contentinfo", { name: "Status" });
    expect(await within(status).findByText("Engine ready")).toBeInTheDocument();
    expect(await within(status).findByText("9,184 benchmark results")).toBeInTheDocument();
    expect(within(status).getByText(/StochastiQ 9\.9\.9/)).toBeInTheDocument();

    fireEvent.keyDown(window, { key: "k", ctrlKey: true });
    const dialog = await screen.findByRole("dialog", { name: "Search" });
    fireEvent.change(within(dialog).getByRole("combobox"), { target: { value: "cost" } });
    expect(within(dialog).getByRole("option", { name: /Cost model/ })).toBeInTheDocument();
    expect(within(dialog).queryByRole("option", { name: /Training a circuit/ })).not.toBeInTheDocument();
    fireEvent.keyDown(dialog, { key: "Escape" });
    expect(screen.queryByRole("dialog", { name: "Search" })).not.toBeInTheDocument();
  });

  it("revient à la connexion quand l'API n'est pas en mode local", async () => {
    renderApp((url) => (url.endsWith("/local/session") ? json(404, { detail: "Mode local désactivé." }) : json(401, {})));
    expect(await screen.findByText("Page de connexion")).toBeInTheDocument();
  });

  it("signale une API injoignable au démarrage", async () => {
    renderApp(() => Promise.reject(new TypeError("réseau")));
    expect(await screen.findByRole("alert")).toHaveTextContent("API unreachable");
  });
});
