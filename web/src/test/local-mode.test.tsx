import { render, screen, within } from "@testing-library/react";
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
    expect(await screen.findByRole("heading", { name: "Le quantique vaut-il le coup pour ma distribution ?" })).toBeInTheDocument();
    const nav = screen.getByRole("navigation", { name: "Navigation principale" });
    for (const label of ["1. Problème", "2. Ansatz", "3. Entraînement", "4. Recommandation", "Outils avancés"]) {
      expect(within(nav).getByText(label)).toBeInTheDocument();
    }
    expect(within(nav).queryByText("Équipe")).not.toBeInTheDocument();
    expect(within(nav).queryByText("Tous les projets")).not.toBeInTheDocument();
    expect(within(nav).queryByRole("button", { name: "Se déconnecter" })).not.toBeInTheDocument();
    expect(sessionStorage.getItem("stochastiq.token")).toBe("jeton-local");
  });

  it("revient à la connexion quand l'API n'est pas en mode local", async () => {
    renderApp((url) => (url.endsWith("/local/session") ? json(404, { detail: "Mode local désactivé." }) : json(401, {})));
    expect(await screen.findByText("Page de connexion")).toBeInTheDocument();
  });

  it("signale une API injoignable au démarrage", async () => {
    renderApp(() => Promise.reject(new TypeError("réseau")));
    expect(await screen.findByRole("alert")).toHaveTextContent("API injoignable");
  });
});
