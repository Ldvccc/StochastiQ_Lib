import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import { afterEach, describe, expect, it, vi } from "vitest";

import type { LicenceStatus, Project, Role } from "../api/types";
import { LicenceProvider } from "../components/LicenceContext";
import { ProjectContextProvider } from "../components/ProjectContext";
import { can, DEFAULT_PERMISSIONS, deniedReason } from "../lib/roles";
import { groupByQuestion, latestPerProblem, needsRestudy, quarterOf, ReportsPage, type SavedStudy } from "../pages/ReportsPage";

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
    edition: "2026-Q4",
    question_id: null,
    question_name: name,
    settings: { preference: 0, tolerance: 0.1 },
    created_at: when,
    ...extra,
  };
}

// Question « Portfolio » : deux tailles (problèmes 1 et 4) ; question « Credit risk » : un problème.
const STUDIES = [
  saved(3, 1, "Portfolio", "GO", "2027-01-10T09:00:00+00:00", { question_id: 10, client: "ACME", machines: ["IBM Heron"] }),
  saved(4, 4, "Portfolio 8 qubits", "NOT YET", "2026-12-20T09:00:00+00:00", { question_id: 10, question_name: "Portfolio", n_qubits: 8 }),
  saved(2, 2, "Credit risk", "NOT YET", "2026-12-01T09:00:00+00:00", { question_id: 11 }),
  saved(1, 1, "Portfolio", "NOT YET", "2026-10-02T09:00:00+00:00", { question_id: 10, edition: null }),
];

const LICENCE: LicenceStatus = {
  state: "active",
  enforced: true,
  can_compute: true,
  licence: { licence_id: "SQ-L-1", customer: "ACME", kind: "licence", questions: 3, issued: "2027-01-01", expires: "2027-12-31", days_left: 300 },
  questions_used: [],
  edition: { edition: "2027-Q1", released: "2027-01-05", notes: [] },
};

function renderPage(role: Role = "owner", withLicence = false) {
  const project: Project = { id: 1, name: "Démo", slug: "demo", description: "", share_results: false, created_by: 1, created_at: "", role };
  const page = (
    <ProjectContextProvider value={{ project, permissions: DEFAULT_PERMISSIONS, can: (a) => can(role, a), reason: (a) => deniedReason(a), reload: () => {} }}>
      <ReportsPage />
    </ProjectContextProvider>
  );
  render(
    <MemoryRouter initialEntries={["/projects/1/rapports"]} future={{ v7_startTransition: true, v7_relativeSplatPath: true }}>
      {withLicence ? <LicenceProvider>{page}</LicenceProvider> : page}
    </MemoryRouter>,
  );
}

afterEach(() => {
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
});

describe("archive des études (Reports)", () => {
  it("trimestres, regroupement par question métier, veille par édition", () => {
    expect(quarterOf("2026-10-02T09:00:00+00:00")).toBe("Q4 2026");
    expect(quarterOf("2027-01-10T09:00:00")).toBe("Q1 2027");
    const groups = groupByQuestion(STUDIES);
    expect(groups.map((g) => [g.name, g.studies.map((s) => s.id)])).toEqual([
      ["Portfolio", [3, 4, 1]],
      ["Credit risk", [2]],
    ]);
    // La veille refait la dernière étude de chaque taille.
    expect(latestPerProblem(groups[0]).map((s) => s.id)).toEqual([3, 4]);
    expect(needsRestudy(groups[0], "2026-Q4")).toBe(false);
    expect(needsRestudy(groups[0], "2027-Q1")).toBe(true);
    expect(needsRestudy(groups[0], null)).toBe(false);
    // Étude sans question (problème supprimé avant la migration) : regroupée par son nom.
    expect(groupByQuestion([saved(5, null, "Old", "GO", "2026-11-01T00:00:00Z", { question_name: null })])[0].key).toBe("nOld");
  });

  it("liste les études, marque le verdict qui change, rouvre un rapport gardé", async () => {
    const opened: string[] = [];
    vi.spyOn(window, "open").mockImplementation((url) => {
      opened.push(String(url));
      return { addEventListener: () => {}, focus: () => {}, print: () => {} } as unknown as Window;
    });
    vi.stubGlobal("URL", Object.assign(URL, { createObjectURL: () => "blob:x", revokeObjectURL: () => {} }));
    const fetchMock = vi.fn((url: string) => {
      const body = url.endsWith("/studies") ? STUDIES : { ...STUDIES[3], summary_html: "<html>old</html>", report_html: "<html>r</html>", model: null, study: {} };
      return Promise.resolve(new Response(JSON.stringify(body), { status: 200 }));
    });
    vi.stubGlobal("fetch", fetchMock);
    renderPage();
    const portfolio = await screen.findByRole("region", { name: "Portfolio" });
    expect(screen.getByText("2 business questions, 4 studies; latest verdict GO for 1 of them.")).toBeInTheDocument();
    expect(within(portfolio).getByText(/3 studies · 2 sizes · latest Q1 2027, edition 2026-Q4/)).toBeInTheDocument();
    // Le verdict change par rapport à l'étude précédente du même problème (pas de la variante à 8 qubits).
    expect(within(portfolio).getAllByText("changed (was NOT YET)")).toHaveLength(1);
    expect(within(portfolio).getByText("ACME")).toBeInTheDocument();
    expect(within(portfolio).getByText("IBM Heron")).toBeInTheDocument();
    expect(within(portfolio).getByRole("link", { name: "New study" })).toHaveAttribute("href", "/projects/1/recommandation?problem=1");
    const rows = within(portfolio).getAllByRole("row");
    await userEvent.click(within(rows[3]).getByRole("button", { name: "Summary" }));
    expect(fetchMock.mock.calls.some(([u]) => u.endsWith("/studies/1"))).toBe(true);
    expect(opened).toEqual(["blob:x"]);
  });

  it("nouvelle édition installée : les questions à réétudier sont signalées", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn((url: string) => Promise.resolve(new Response(JSON.stringify(url.endsWith("/licence") ? LICENCE : STUDIES), { status: 200 }))),
    );
    renderPage("owner", true);
    expect(await screen.findByText(/Edition 2027-Q1 is installed. 2 questions were last studied with an older edition./)).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Re-study all (3)" })).toBeEnabled();
    const portfolio = screen.getByRole("region", { name: "Portfolio" });
    expect(within(portfolio).getByRole("button", { name: "Re-study with edition 2027-Q1" })).toBeInTheDocument();
  });

  it("lecteur : la suppression est désactivée", async () => {
    vi.stubGlobal("fetch", vi.fn(() => Promise.resolve(new Response(JSON.stringify(STUDIES.slice(2, 3)), { status: 200 }))));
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
