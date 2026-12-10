import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import { LossChart } from "../components/charts";
import { NO_NOISE_CHOICE, NoiseProfileField } from "../components/science";
import { degradationSentence, noiseEvaluationSentence, profileLabel, trainingSentence, type TrainingResult } from "../lib/reading";
import { trainingErrors, type TrainingForm } from "../pages/TrainingPage";

function result(tvd: number, chowLiu: number): TrainingResult {
  const metrics = (t: number) => ({ kl: t, tvd: t, hellinger: t });
  return {
    history: [1, 0.5, 0.1],
    metrics: metrics(tvd),
    n_parameters: 8,
    n_iterations: 200,
    loss: "kl",
    optimizer: "adam",
    probabilities: [0.25, 0.25, 0.25, 0.25],
    baselines: {
      independent: { probabilities: [], metrics: metrics(0.3), n_parameters: 2 },
      chow_liu: { probabilities: [], metrics: metrics(chowLiu), n_parameters: 3 },
    },
  };
}

const FORM: TrainingForm = { problem: 1, ansatz: "cat:hardware_efficient", layers: 2, loss: "kl", optimizer: "adam", max_iter: 200, learning_rate: 0.1, exact: true, shots: 1000, seed: 0, noise: NO_NOISE_CHOICE, noiseTopology: "line" };

describe("entraînement", () => {
  it("phrase : l'ansatz fait mieux que les références", () => {
    const s = trainingSentence(result(0.01, 0.05), null);
    expect(s).toBe(
      "After 200 iterations (KL loss, Adam), the ansatz reaches a TVD of 0.0100 with 8 parameters. " +
        "It beats every classical baseline with at most 8 parameters by more than 10%; the best one (Chow-Liu tree, 3 parameters) reaches 0.0500. " +
        "A single initialisation, in exact noiseless simulation.",
    );
  });

  it("phrase : une référence classique fait mieux", () => {
    const s = trainingSentence(result(0.2, 0.05), 1000);
    expect(s).toContain('The classical baseline "Chow-Liu tree" does better: TVD of 0.0500 with 3 parameters, vs 8 for the ansatz.');
    expect(s).toContain("1000 shots per evaluation");
  });

  it("phrase : références fortes, libellé et budget", () => {
    const r = result(0.05, 0.2);
    r.baselines.rbm = { probabilities: [], metrics: { kl: 0, tvd: 0.01, hellinger: 0 }, n_parameters: 7 };
    expect(trainingSentence(r, null)).toContain('The classical baseline "restricted Boltzmann machine" does better: TVD of 0.0100 with 7 parameters, vs 8 for the ansatz.');
  });

  it("phrase : équivalence sous 10 % d'écart, dont le cas réel 0,0585 contre 0,0588", () => {
    const s = trainingSentence(result(0.0585, 0.0588), null);
    expect(s).toContain(
      'Equivalent to the best classical baseline (gap below 10%): "Chow-Liu tree" reaches 0.0588 with 3 parameters, vs 8 for the ansatz.',
    );
    expect(s).not.toContain("fait mieux");
    expect(trainingSentence(result(0.0529, 0.0588), null)).toContain("It beats"); // 0,0529 < 0,9 × 0,0588
    expect(trainingSentence(result(0.065, 0.0588), null)).toContain("does better: TVD of 0.0588"); // 0,065 > 1,1 × 0,0588
  });

  it("validation du formulaire", () => {
    expect(trainingErrors(FORM, 2, null)).toEqual({});
    expect(trainingErrors({ ...FORM, loss: "tvd" }, 2, null).optimizer).toBe("TVD is not differentiable: choose SPSA or COBYLA.");
    expect(trainingErrors({ ...FORM, max_iter: 9 }, 2, null).max_iter).toBeDefined();
    expect(trainingErrors({ ...FORM, exact: false, shots: 50 }, 2, null).shots).toBeDefined();
    expect(trainingErrors({ ...FORM, problem: null }, null, null).problem).toBeDefined();
    expect(trainingErrors(FORM, 2, 3).ansatz).toBe("This ansatz fixes 3 qubits, the problem has 2.");
  });

  it("taux personnalisés validés entre 0 et 0,5", () => {
    const custom = { mode: "custom" as const, rates: { p1: 0.6, p2: 0.01, readout: NaN } };
    const errors = trainingErrors({ ...FORM, noise: custom }, 2, null);
    expect(errors.p1).toBe("Rate between 0 and 0.5.");
    expect(errors.readout).toBe("Rate between 0 and 0.5.");
    expect(errors.p2).toBeUndefined();
    expect(trainingErrors({ ...FORM, noise: { ...custom, mode: "fort" } }, 2, null)).toEqual({});
  });

  it("phrases du bruit", () => {
    expect(profileLabel("fort")).toBe('"high"');
    expect(profileLabel({ p1: 0.001, p2: 0.01, readout: 0.02 })).toBe("custom (p1 0.001; p2 0.01; readout 0.02)");
    const trained = { ...result(0.01, 0.05), noise: { profile: "fort" as const, topology: "line" as const, probabilities: [], metrics: { kl: 0, tvd: 0.0821, hellinger: 0 } } };
    expect(noiseEvaluationSentence(trained)).toBe(
      'With the same learned parameters, under the "high" noise (line topology), the TVD goes from 0.0100 to 0.0821. ' +
        "Noise profiles are orders of magnitude, not calibrations of real machines.",
    );
    const noise = { mean_tvd: 0.1234, std_tvd: 0.02, tvds: Array(20).fill(0.1234), profile: { p1: 0.001, p2: 0.005, readout: 0.01 }, topology: "line" as const };
    expect(degradationSentence(noise, "moyen")).toContain("deviates on average by 0.1234 in TVD from the ideal output (standard deviation 0.0200, 20 random parameter sets)");
  });

  it("liste de bruit : les taux n'apparaissent qu'en mode personnalisé", () => {
    const { rerender } = render(<NoiseProfileField label="Bruit" choice={NO_NOISE_CHOICE} onChange={() => {}} errors={{}} />);
    expect(screen.getByRole("option", { name: "High (p1 0.01, p2 0.02, readout 0.05)" })).toBeInTheDocument();
    expect(screen.queryByLabelText("Readout error")).not.toBeInTheDocument();
    rerender(<NoiseProfileField label="Bruit" choice={{ ...NO_NOISE_CHOICE, mode: "custom" }} onChange={() => {}} errors={{ p2: "Rate between 0 and 0.5." }} />);
    expect(screen.getByLabelText("Readout error")).toHaveValue(0.01);
    expect(screen.getByText("Rate between 0 and 0.5.")).toBeInTheDocument();
  });

  it("courbe de perte en échelle log, graduations françaises", () => {
    const { container } = render(<LossChart width={600} history={[0.8, 0.2, 0.05, 0.004, 0]} />);
    expect(container.querySelector(".recharts-line-curve")).toBeInTheDocument();
    expect(screen.getByText("0.01")).toBeInTheDocument();
    expect(screen.getByText("0.1")).toBeInTheDocument();
  });
});
