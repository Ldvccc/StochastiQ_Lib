import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import { afterEach, describe, expect, it, vi } from "vitest";

import type { BusinessQuestion, LicenceStatus, Precheck, Problem, Project } from "../api/types";
import { LicenceBanner, LicenceProvider } from "../components/LicenceContext";
import { ActivationPanel, PrecheckCard, questionsLeft } from "../components/QuestionActivation";
import { ProjectContextProvider } from "../components/ProjectContext";
import { can, DEFAULT_PERMISSIONS, deniedReason } from "../lib/roles";
import { LicencePage } from "../pages/LicencePage";
import { ProblemsPage } from "../pages/ProblemsPage";

const ACTIVE: LicenceStatus = {
  state: "active",
  enforced: true,
  can_compute: true,
  licence: { licence_id: "SQ-L-2027-001", customer: "ACME Bank", kind: "licence", questions: 3, issued: "2027-01-01", expires: "2027-12-31", days_left: 340 },
  questions_used: [{ question_id: 10, name: "Credit defaults", project_id: 1, activated_at: "2027-01-12T10:00:00" }],
  edition: { edition: "2027-Q1", released: "2027-01-05", notes: ["Benchmark database: 12,000 results."] },
};

const QUESTIONS: BusinessQuestion[] = [
  { id: 10, name: "Credit defaults", created_at: "", counted: true, active: true, examples_only: false, problems: [{ id: 1, name: "Credit defaults", n_qubits: 6, origin: "csv" }] },
  { id: 11, name: "Energy load", created_at: "", counted: false, active: false, examples_only: false, problems: [{ id: 2, name: "Energy load", n_qubits: 6, origin: "csv" }] },
  { id: 12, name: "Gauss", created_at: "", counted: false, active: true, examples_only: true, problems: [{ id: 3, name: "Gauss", n_qubits: 4, origin: "reference" }] },
];

const PROJECT: Project = { id: 1, name: "Démo", slug: "demo", description: "", share_results: false, created_by: 1, created_at: "", role: "owner" };

function renderWith(children: React.ReactNode) {
  render(
    <MemoryRouter future={{ v7_startTransition: true, v7_relativeSplatPath: true }}>
      <ProjectContextProvider value={{ project: PROJECT, permissions: DEFAULT_PERMISSIONS, can: (a) => can("owner", a), reason: (a) => deniedReason(a), reload: () => {} }}>
        <LicenceProvider>{children}</LicenceProvider>
      </ProjectContextProvider>
    </MemoryRouter>,
  );
}

afterEach(() => {
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
});

describe("licence", () => {
  it("écran Licence : état, questions comptées, édition, installation d'un fichier", async () => {
    let installed = false;
    const fetchMock = vi.fn((url: string, init?: RequestInit) => {
      let body: unknown = url.endsWith("/questions") ? QUESTIONS : installed ? ACTIVE : { ...ACTIVE, state: "none", can_compute: false, licence: null, questions_used: [] };
      if (url.endsWith("/licence") && init?.method === "POST") {
        installed = true;
        body = ACTIVE;
      }
      return Promise.resolve(new Response(JSON.stringify(body), { status: 200 }));
    });
    vi.stubGlobal("fetch", fetchMock);
    renderWith(<LicencePage />);
    expect(await screen.findByText(/No licence file is installed yet/)).toBeInTheDocument();
    expect(screen.getByRole("alert")).toHaveTextContent("No licence is installed: calculations are disabled.");

    const content = '{"format":"stochastiq-licence/1"}';
    const file = new File([content], "SQ-L-2027-001.sqlic");
    Object.defineProperty(file, "text", { value: () => Promise.resolve(content) });
    await userEvent.upload(screen.getByLabelText("Licence file"), file);
    expect(await screen.findByText("Licence SQ-L-2027-001 installed for ACME Bank, valid until 2027-12-31.")).toBeInTheDocument();
    const [, init] = fetchMock.mock.calls.find(([u, i]) => u.endsWith("/licence") && i?.method === "POST") as unknown as [string, RequestInit];
    expect(JSON.parse(String(init.body))).toEqual({ content });

    expect(await screen.findByText("ACME Bank")).toBeInTheDocument();
    expect(screen.getByText("1 of 3 questions")).toBeInTheDocument();
    expect(screen.getByRole("img", { name: "1 of 3 questions activated" })).toBeInTheDocument();
    expect(screen.getByRole("cell", { name: "Credit defaults" })).toBeInTheDocument();
    // Les questions pas encore activées sont listées ; les exemples livrés jamais.
    expect(screen.getByText(/Not activated in this project: Energy load\./)).toBeInTheDocument();
    expect(screen.getByText("edition 2027-Q1")).toBeInTheDocument();
    expect(screen.getByText("Benchmark database: 12,000 results.")).toBeInTheDocument();
  });

  it("bandeau : calculs désactivés sans licence valide, fin proche signalée", async () => {
    vi.stubGlobal("fetch", vi.fn(() => Promise.resolve(new Response(JSON.stringify({ ...ACTIVE, state: "expired", can_compute: false }), { status: 200 }))));
    renderWith(<LicenceBanner base="/projects/1" />);
    expect(await screen.findByRole("alert")).toHaveTextContent("Your licence has ended: calculations are disabled.");
    expect(screen.getByRole("link", { name: "Open Licence" })).toHaveAttribute("href", "/projects/1/licence");
  });

  it("fin de licence dans moins de 30 jours", async () => {
    const soon = { ...ACTIVE, licence: { ...ACTIVE.licence!, days_left: 12 } };
    vi.stubGlobal("fetch", vi.fn(() => Promise.resolve(new Response(JSON.stringify(soon), { status: 200 }))));
    renderWith(<LicenceBanner base="/projects/1" />);
    expect(await screen.findByText(/Your licence ends in 12 days \(2027-12-31\)/)).toBeInTheDocument();
  });

  it("import d'un CSV : variante d'une question existante", async () => {
    const fetchMock = vi.fn((url: string, init?: RequestInit) => {
      if (url.endsWith("/problems/9")) return new Promise<Response>(() => {});
      const body = init?.method === "POST" ? { id: 9 } : url.endsWith("/questions") ? QUESTIONS : url.endsWith("/licence") ? ACTIVE : [];
      return Promise.resolve(new Response(JSON.stringify(body), { status: init?.method === "POST" ? 201 : 200 }));
    });
    vi.stubGlobal("fetch", fetchMock);
    renderWith(<ProblemsPage />);
    await userEvent.click(screen.getByRole("tab", { name: "CSV file" }));
    await userEvent.type(screen.getByLabelText("Name"), "Credit defaults, 8 qubits");
    const question = screen.getByLabelText("Business question");
    await screen.findByRole("option", { name: "Same data as: Credit defaults (activated)" });
    expect(screen.queryByRole("option", { name: /Gauss/ })).not.toBeInTheDocument();
    await userEvent.selectOptions(question, "10");
    const content = "bits,p\n00,0.5\n11,0.5\n";
    const file = new File([content], "p.csv", { type: "text/csv" });
    Object.defineProperty(file, "text", { value: () => Promise.resolve(content) });
    await userEvent.upload(screen.getByLabelText(/CSV file \(at most/), file);
    await userEvent.click(screen.getByRole("button", { name: "Import the CSV" }));
    const [, init] = fetchMock.mock.calls.find(([u, i]) => u.endsWith("/problems/csv") && i?.method === "POST") as unknown as [string, RequestInit];
    expect(JSON.parse(String(init.body))).toMatchObject({ name: "Credit defaults, 8 qubits", format: "probabilities", question_id: 10 });
  });

  it("places de questions restantes", () => {
    expect(questionsLeft(1, 3)).toEqual({ left: 2, label: "2 of 3 left" });
    expect(questionsLeft(4, 3)).toEqual({ left: 0, label: "0 of 3 left" });
    expect(questionsLeft(5, null)).toEqual({ left: null, label: "unlimited" });
  });

  const ENERGY: Problem = {
    id: 2,
    name: "Energy load",
    n_qubits: 6,
    origin: "csv",
    source_params: {},
    features: { n_qubits: 6, entropy: 3, support_fraction: 1, max_probability: 0.1, mean_mutual_information: 0.1 },
    question_id: 11,
    question_name: "Energy load",
    active: false,
    created_by: 1,
    created_at: "",
    probabilities: [],
  };

  it("activation d'une question : confirmation, appel, puis rechargement", async () => {
    const fetchMock = vi.fn((_url: string, init?: RequestInit) => {
      const body = init?.method === "POST" ? { ...QUESTIONS[1], counted: true, active: true } : ACTIVE;
      return Promise.resolve(new Response(JSON.stringify(body), { status: 200 }));
    });
    vi.stubGlobal("fetch", fetchMock);
    const confirm = vi.spyOn(window, "confirm").mockReturnValue(true);
    const activated = vi.fn();
    renderWith(<ActivationPanel problem={ENERGY} onActivated={activated} />);
    const button = await screen.findByRole("button", { name: "Activate this question (2 of 3 left)" });
    expect(screen.getByText(/You can look at this data and its pre-diagnostic for free/)).toBeInTheDocument();
    await userEvent.click(button);
    expect(confirm).toHaveBeenCalledWith(expect.stringContaining("uses one of your licence questions (2 of 3 left) until 2027-12-31"));
    expect(fetchMock.mock.calls.some(([u, i]) => u.endsWith("/projects/1/questions/11/activate") && i?.method === "POST")).toBe(true);
    await vi.waitFor(() => expect(activated).toHaveBeenCalled());
  });

  it("activation : refus de confirmer, licence pleine, question déjà activée", async () => {
    const full = { ...ACTIVE, licence: { ...ACTIVE.licence!, questions: 1 } };
    const fetchMock = vi.fn(() => Promise.resolve(new Response(JSON.stringify(full), { status: 200 })));
    vi.stubGlobal("fetch", fetchMock);
    renderWith(<ActivationPanel problem={ENERGY} onActivated={() => {}} />);
    expect(await screen.findByRole("button", { name: "Activate this question (0 of 1 left)" })).toBeDisabled();
    expect(screen.getByText(/All the questions of your licence are activated/)).toBeInTheDocument();
  });

  it("question activée : pastille, rien à cliquer", async () => {
    vi.stubGlobal("fetch", vi.fn(() => Promise.resolve(new Response(JSON.stringify(ACTIVE), { status: 200 }))));
    renderWith(<ActivationPanel problem={{ ...ENERGY, active: true }} onActivated={() => {}} />);
    expect(await screen.findByRole("status")).toHaveTextContent("Activated Business question “Energy load”: recommendations, trainings and studies on this data are unlimited until 2027-12-31");
    expect(screen.queryByRole("button")).not.toBeInTheDocument();
  });

  it("sans licence exigée (développement), pas de panneau d'activation", async () => {
    vi.stubGlobal("fetch", vi.fn(() => Promise.resolve(new Response(JSON.stringify({ ...ACTIVE, state: "not_required", enforced: false }), { status: 200 }))));
    const { container } = render(
      <MemoryRouter future={{ v7_startTransition: true, v7_relativeSplatPath: true }}>
        <ProjectContextProvider value={{ project: PROJECT, permissions: DEFAULT_PERMISSIONS, can: (a) => can("owner", a), reason: (a) => deniedReason(a), reload: () => {} }}>
          <LicenceProvider>
            <ActivationPanel problem={ENERGY} onActivated={() => {}} />
          </LicenceProvider>
        </ProjectContextProvider>
      </MemoryRouter>,
    );
    await vi.waitFor(() => expect(vi.mocked(fetch)).toHaveBeenCalled());
    await new Promise((r) => setTimeout(r, 0));
    expect(container).toBeEmptyDOMElement();
  });

  it("pré-diagnostic : couverture, cas proches, taille, échantillons, sans verdict", async () => {
    const pre: Precheck = {
      n_qubits: 10,
      levels: 1024,
      neighbours: [],
      coverage: "partial",
      families: [{ family: "log_normal", count: 2 }, { family: "csv", count: 1 }],
      database: { problems: 1200, min_qubits: 2, max_qubits: 8 },
      within_database_sizes: false,
      samples: { training_rows: 3000, per_level: 2 },
    };
    vi.stubGlobal("fetch", vi.fn(() => Promise.resolve(new Response(JSON.stringify(pre), { status: 200 }))));
    renderWith(<PrecheckCard problemId={2} />);
    expect(await screen.findByText(/Partly covered/)).toBeInTheDocument();
    expect(screen.getByText("Closest known cases: log normal (2), client data, among 1,200 problems measured.")).toBeInTheDocument();
    expect(screen.getByText(/outside the sizes measured in the database \(2 to 8 qubits\): the recommendation extrapolates/)).toBeInTheDocument();
    expect(screen.getByText(/3,000 training samples, 2 per level: few samples per level/)).toBeInTheDocument();
    expect(screen.queryByText(/stay classical|go to hardware/i)).not.toBeInTheDocument();
  });

  it("import des mêmes données sous un autre nom : rattachement proposé", async () => {
    const created = { ...ENERGY, id: 9, name: "Energy copy", question_id: 13, question_name: "Energy copy", same_data_as: [{ problem_id: 2, name: "Energy load", question_id: 11, question_name: "Energy load" }] };
    const fetchMock = vi.fn((url: string, init?: RequestInit) => {
      if (url.endsWith("/problems/9") && init?.method !== "PATCH") return new Promise<Response>(() => {});
      const body = init?.method === "POST" ? created : init?.method === "PATCH" ? { ...created, question_id: 11 } : url.endsWith("/questions") ? QUESTIONS : url.endsWith("/licence") ? ACTIVE : [];
      return Promise.resolve(new Response(JSON.stringify(body), { status: init?.method === "POST" ? 201 : 200 }));
    });
    vi.stubGlobal("fetch", fetchMock);
    renderWith(<ProblemsPage />);
    await userEvent.click(screen.getByRole("tab", { name: "CSV file" }));
    await userEvent.type(screen.getByLabelText("Name"), "Energy copy");
    const content = "bits,p\n00,0.5\n11,0.5\n";
    const file = new File([content], "p.csv", { type: "text/csv" });
    Object.defineProperty(file, "text", { value: () => Promise.resolve(content) });
    await userEvent.upload(screen.getByLabelText(/CSV file \(at most/), file);
    await userEvent.click(screen.getByRole("button", { name: "Import the CSV" }));
    expect(await screen.findByText(/“Energy copy” has the same data as the business question “Energy load”/)).toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: "Attach to “Energy load”" }));
    const [, init] = fetchMock.mock.calls.find(([u, i]) => u.endsWith("/problems/9") && i?.method === "PATCH") as unknown as [string, RequestInit];
    expect(JSON.parse(String(init.body))).toEqual({ question_id: 11 });
    await vi.waitFor(() => expect(screen.queryByText(/has the same data as/)).not.toBeInTheDocument());
  });

  it("exemple livré : toujours ouvert, jamais compté, et l'écran le dit", async () => {
    vi.stubGlobal("fetch", vi.fn(() => Promise.resolve(new Response(JSON.stringify(ACTIVE), { status: 200 }))));
    renderWith(<ActivationPanel problem={{ ...ENERGY, origin: "reference", example: true, active: true }} onActivated={() => {}} />);
    expect(await screen.findByRole("status")).toHaveTextContent("Example delivered with StochastiQ: always open, and never counted by the licence.");
    expect(screen.queryByRole("button")).not.toBeInTheDocument();
  });

  it("forme de référence créée par le client : une question comme les autres, à activer", async () => {
    vi.stubGlobal("fetch", vi.fn(() => Promise.resolve(new Response(JSON.stringify(ACTIVE), { status: 200 }))));
    renderWith(<ActivationPanel problem={{ ...ENERGY, origin: "reference", example: false, active: false }} onActivated={() => {}} />);
    expect(await screen.findByRole("button", { name: "Activate this question (2 of 3 left)" })).toBeEnabled();
  });

  it("import par formule : modèle de départ, paramètres, domaine, envoi", async () => {
    const created = { ...ENERGY, id: 9, name: "Returns", origin: "formula", same_data_as: [] };
    const fetchMock = vi.fn((url: string, init?: RequestInit) => {
      if (url.endsWith("/problems/9") && init?.method !== "PATCH") return new Promise<Response>(() => {});
      const body = init?.method === "POST" ? created : url.endsWith("/questions") ? QUESTIONS : url.endsWith("/licence") ? ACTIVE : [];
      return Promise.resolve(new Response(JSON.stringify(body), { status: init?.method === "POST" ? 201 : 200 }));
    });
    vi.stubGlobal("fetch", fetchMock);
    renderWith(<ProblemsPage />);
    await userEvent.click(screen.getByRole("tab", { name: "Formula" }));
    const form = screen.getByRole("form", { name: "Problem from a formula" });
    await userEvent.type(within(form).getByLabelText("Name"), "Returns");
    await userEvent.selectOptions(within(form).getByLabelText("Start from"), "Correlated pair (x, y)");
    expect(within(form).getByLabelText("Formula, in x, y")).toHaveValue("exp(-(x^2 - 2*r*x*y + y^2) / (2*(1-r^2)))");
    // 5 qubits ne se partagent pas entre 2 variables.
    const qubits = within(form).getByLabelText(/^Qubits/);
    await userEvent.clear(qubits);
    await userEvent.type(qubits, "5");
    expect(within(form).getByText("5 qubits cannot be split between 2 variables.")).toBeInTheDocument();
    expect(within(form).getByRole("button", { name: "Create from the formula" })).toBeDisabled();
    await userEvent.clear(qubits);
    await userEvent.type(qubits, "6");
    const params = within(form).getByLabelText(/^Parameters/);
    await userEvent.clear(params);
    await userEvent.type(params, "r=oops");
    expect(within(form).getByText('Invalid parameter: "r=oops" (expected name=value).')).toBeInTheDocument();
    await userEvent.clear(params);
    await userEvent.type(params, "r=0,5");
    await userEvent.click(within(form).getByRole("button", { name: "Create from the formula" }));
    const [, init] = fetchMock.mock.calls.find(([u, i]) => u.endsWith("/problems/formula") && i?.method === "POST") as unknown as [string, RequestInit];
    expect(JSON.parse(String(init.body))).toEqual({
      name: "Returns",
      kind: "density",
      expression: "exp(-(x^2 - 2*r*x*y + y^2) / (2*(1-r^2)))",
      n_qubits: 6,
      parameters: { r: 0.5 },
      ranges: [
        [-3, 3],
        [-3, 3],
      ],
      encoding: "binary",
    });
  });
});
