import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import { describe, expect, it, vi } from "vitest";

import type { Problem, Project } from "../api/types";
import { ProjectContextProvider } from "../components/ProjectContext";
import { can, DEFAULT_PERMISSIONS, deniedReason } from "../lib/roles";

import { bitstring, DistributionChart } from "../components/charts";
import { describeEvent } from "../lib/activity";
import { parseRanges, ProblemsPage } from "../pages/ProblemsPage";

describe("problèmes", () => {
  it("chaînes de bits little-endian, qubit n-1 à gauche", () => {
    expect(bitstring(1, 2)).toBe("01");
    expect(bitstring(6, 3)).toBe("110");
  });

  it("histogramme d'une distribution : une barre par état", () => {
    const { container } = render(<DistributionChart width={600} probabilities={[0.25, 0, 0, 0.75]} />);
    expect(container.querySelectorAll(".recharts-bar-rectangle")).toHaveLength(4);
    const ticks = [...container.querySelectorAll(".recharts-xAxis .recharts-cartesian-axis-tick-value")].map((t) => t.textContent);
    expect(ticks).toEqual(["00", "01", "10", "11"]);
  });

  it("au-delà de 4 qubits, les étiquettes d'états sont remplacées par le nombre d'états", () => {
    render(<DistributionChart width={600} probabilities={Array(32).fill(1 / 32)} />);
    expect(screen.getByText("32 states (qubit n-1 on the left)")).toBeInTheDocument();
  });

  it("lecture des intervalles min:max", () => {
    expect(parseRanges("0:10; 0:4")).toEqual({ ranges: [[0, 10], [0, 4]] });
    expect(parseRanges("0,5:1,5")).toEqual({ ranges: [[0.5, 1.5]] });
    expect(parseRanges("")).toEqual({ error: 'Enter at least one "min:max" range.' });
    expect(parseRanges("1:1")).toEqual({ error: 'Empty range: "1:1" (max must exceed min).' });
    expect(parseRanges("a:b")).toEqual({ error: 'Invalid range: "a:b".' });
  });

  it("événement problem_added", () => {
    const text = describeEvent({
      id: 1,
      type: "problem_added",
      user: { id: 1, name: "Ada" },
      payload: { problem_id: 3, name: "Prix", n_qubits: 4, origin: "csv" },
      created_at: "2026-11-08T00:00:00",
    });
    expect(text).toBe('Ada added the problem "Prix" (4 qubits, CSV file).');
  });

  it("import d'échantillons : 30 % mis de côté pour le test par défaut, bornes vérifiées", async () => {
    // Le problème créé, complet. Après l'import, la page ouvre sa fiche (GET /problems/9) : cette requête
    // reste en attente, la fiche (et son graphique, qui demande ResizeObserver) n'est pas l'objet du test.
    const created: Problem = {
      id: 9,
      name: "Jours",
      n_qubits: 4,
      origin: "csv",
      source_params: { format: "samples", holdout: { train_rows: 2, test_rows: 1 } },
      features: { n_qubits: 4, entropy: 0.5, support_fraction: 0.25, max_probability: 0.5, mean_mutual_information: 0 },
      created_by: 1,
      created_at: "",
      probabilities: Array(16).fill(1 / 16),
      holdout_probabilities: null,
    };
    const fetchMock = vi.fn((url: string, init?: RequestInit) => {
      if (url.endsWith("/problems/9")) return new Promise<Response>(() => {});
      const body = init?.method === "POST" ? created : [];
      return Promise.resolve(new Response(JSON.stringify(body), { status: init?.method === "POST" ? 201 : 200 }));
    });
    vi.stubGlobal("fetch", fetchMock);
    const project: Project = { id: 1, name: "Démo", slug: "demo", description: "", share_results: false, created_by: 1, created_at: "", role: "owner" };
    render(
      <MemoryRouter future={{ v7_startTransition: true, v7_relativeSplatPath: true }}>
        <ProjectContextProvider value={{ project, permissions: DEFAULT_PERMISSIONS, can: (a) => can("owner", a), reason: (a) => deniedReason(a), reload: () => {} }}>
          <ProblemsPage />
        </ProjectContextProvider>
      </MemoryRouter>,
    );
    await userEvent.click(screen.getByRole("tab", { name: "CSV file" }));
    await userEvent.type(screen.getByLabelText("Name"), "Jours");
    await userEvent.selectOptions(screen.getByLabelText("Format"), "samples");
    const content = "a,b\n0.1,0.2\n0.3,0.4\n";
    const file = new File([content], "jours.csv", { type: "text/csv" });
    // jsdom n'implémente pas File.text().
    Object.defineProperty(file, "text", { value: () => Promise.resolve(content) });
    await userEvent.upload(screen.getByLabelText(/CSV file \(at most/), file);
    await userEvent.clear(screen.getByLabelText(/min:max ranges/));
    await userEvent.type(screen.getByLabelText(/min:max ranges/), "0:1;0:1");
    const holdout = screen.getByLabelText("Held out for testing (%)");
    expect(holdout).toHaveValue(30);
    await userEvent.clear(holdout);
    await userEvent.type(holdout, "5");
    expect(screen.getByText("0 (none), or from 10 to 50%.")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Import the CSV" })).toBeDisabled();
    await userEvent.clear(holdout);
    await userEvent.type(holdout, "30");
    await userEvent.click(screen.getByRole("button", { name: "Import the CSV" }));
    const [, init] = fetchMock.mock.calls.find(([u, i]) => u.endsWith("/problems/csv") && i?.method === "POST") as unknown as [string, RequestInit];
    expect(JSON.parse(String(init.body))).toMatchObject({ format: "samples", n_qubits: 4, ranges: [[0, 1], [0, 1]], holdout: 0.3 });
    await vi.waitFor(() => expect(fetchMock.mock.calls.some(([u]) => u.endsWith("/problems/9"))).toBe(true));
  });
});
