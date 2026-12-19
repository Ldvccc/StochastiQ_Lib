import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import { afterEach, describe, expect, it, vi } from "vitest";

import type { Project, Role } from "../api/types";
import { ProjectContextProvider } from "../components/ProjectContext";
import { can, DEFAULT_PERMISSIONS, deniedReason } from "../lib/roles";
import { groupByProblem, quarterOf, ReportsPage, type SavedStudy } from "../pages/ReportsPage";

function saved(id: number, problem: number | null, name: string, verdict: string, when: string, extra: Partial<SavedStudy> = {}): SavedStudy {
  return {
    id,
    study_id: `SQ-${when.slice(0, 10).replace(/-/g, "")}-${problem ?? 0}`,
    problem_id: problem,
    problem_name: name,
    n_qubits: 6,
    verdict: [verdict, verdict === "GO" ? "Quantum is worth it" : "Classical today, quantum to watch"],
    client: null,
    machines: [],
    base_rows: 9184,
    created_at: when,
    ...extra,
  };
}

const STUDIES = [
  saved(3, 1, "Portfolio", "GO", "2027-01-10T09:00:00+00:00", { client: "ACME", machines: ["IBM Heron"] }),
  saved(2, 2, "Credit risk", "NOT YET", "2026-12-01T09:00:00+00:00"),
  saved(1, 1, "Portfolio", "NOT YET", "2026-10-02T09:00:00+00:00"),
];

function renderPage(role: Role = "owner") {
  const project: Project = { id: 1, name: "Démo", slug: "demo", description: "", share_results: false, created_by: 1, created_at: "", role };
  render(
    <MemoryRouter initialEntries={["/projects/1/rapports"]} future={{ v7_startTransition: true, v7_relativeSplatPath: true }}>
      <ProjectContextProvider value={{ project, permissions: DEFAULT_PERMISSIONS, can: (a) => can(role, a), reason: (a) => deniedReason(a), reload: () => {} }}>
        <ReportsPage />
      </ProjectContextProvider>
    </MemoryRouter>,
  );
}

afterEach(() => {
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
});

describe("archive des études (Reports)", () => {
  it("trimestres et regroupement par problème, le plus récent d'abord", () => {
    expect(quarterOf("2026-10-02T09:00:00+00:00")).toBe("Q4 2026");
    expect(quarterOf("2027-01-10T09:00:00")).toBe("Q1 2027");
    const groups = groupByProblem(STUDIES);
    expect(groups.map((g) => [g.name, g.studies.map((s) => s.id)])).toEqual([
      ["Portfolio", [3, 1]],
      ["Credit risk", [2]],
    ]);
    // Problème supprimé : regroupé par son nom.
    expect(groupByProblem([saved(5, null, "Old", "GO", "2026-11-01T00:00:00Z")])[0].key).toBe("nOld");
  });

  it("liste les études, marque le verdict qui change, rouvre un rapport gardé", async () => {
    const opened: string[] = [];
    vi.spyOn(window, "open").mockImplementation((url) => {
      opened.push(String(url));
      return { addEventListener: () => {}, focus: () => {}, print: () => {} } as unknown as Window;
    });
    vi.stubGlobal("URL", Object.assign(URL, { createObjectURL: () => "blob:x", revokeObjectURL: () => {} }));
    const fetchMock = vi.fn((url: string) => {
      const body = url.endsWith("/studies") ? STUDIES : { ...STUDIES[2], summary_html: "<html>old</html>", report_html: "<html>r</html>", model: null, study: {} };
      return Promise.resolve(new Response(JSON.stringify(body), { status: 200 }));
    });
    vi.stubGlobal("fetch", fetchMock);
    renderPage();
    const portfolio = await screen.findByRole("region", { name: "Portfolio" });
    expect(screen.getByRole("status")).toHaveTextContent("2 problems, 3 studies; latest verdict GO for 1 of them.");
    expect(within(portfolio).getByText(/2 studies · latest Q1 2027/)).toBeInTheDocument();
    expect(within(portfolio).getByText("changed (was NOT YET)")).toBeInTheDocument();
    expect(within(portfolio).getByText("ACME")).toBeInTheDocument();
    expect(within(portfolio).getByText("IBM Heron")).toBeInTheDocument();
    expect(within(portfolio).getByRole("link", { name: "New study" })).toHaveAttribute("href", "/projects/1/recommandation?problem=1");
    const rows = within(portfolio).getAllByRole("row");
    await userEvent.click(within(rows[2]).getByRole("button", { name: "Summary" }));
    expect(fetchMock.mock.calls.some(([u]) => u.endsWith("/studies/1"))).toBe(true);
    expect(opened).toEqual(["blob:x"]);
  });

  it("lecteur : la suppression est désactivée", async () => {
    vi.stubGlobal("fetch", vi.fn(() => Promise.resolve(new Response(JSON.stringify(STUDIES.slice(1, 2)), { status: 200 }))));
    renderPage("viewer");
    const region = await screen.findByRole("region", { name: "Credit risk" });
    expect(within(region).getByRole("button", { name: "Delete" })).toBeDisabled();
  });

  it("archive vide", async () => {
    vi.stubGlobal("fetch", vi.fn(() => Promise.resolve(new Response("[]", { status: 200 }))));
    renderPage();
    expect(await screen.findByText(/No study yet/)).toBeInTheDocument();
  });
});
