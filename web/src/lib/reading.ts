// Phrases de lecture : copie fidèle des règles du dashboard Streamlit (dashboard/ui.py).
// Aucune valeur n'est inventée : tout vient des résultats de l'API.

import { formatNumber, formatMetric } from "./format";

export const ANSATZ_LABELS: Record<string, string> = {
  basic_entangler: "BasicEntangler",
  strongly_entangling: "StronglyEntangling",
  hardware_efficient: "HardwareEfficient",
  rotation_only: "RotationOnly",
  all_to_all: "AllToAll",
  brick_wall: "BrickWall",
  data_reuploading: "DataReuploading",
};

export function ansatzLabel(name: string): string {
  return ANSATZ_LABELS[name] ?? name;
}

/** Libellé d'un ansatz dans les paramètres d'un run : nom du catalogue ou ansatz personnalisé. */
export function refLabel(ref: unknown): string {
  if (typeof ref === "string") return ansatzLabel(ref);
  const custom = (ref as { custom?: { name?: string } } | null)?.custom;
  if (custom?.name) return `${custom.name} (custom)`;
  const id = (ref as { custom_id?: number } | null)?.custom_id;
  return id !== undefined ? `Custom ansatz #${id}` : String(ref);
}

export const LOW_SAMPLES_THRESHOLD = 1000;
export const LOW_SAMPLES_WARNING =
  "With fewer than 1000 samples, expressibility is overestimated. Only compare results obtained with the same number of samples.";

// ---- Comparateur ----

export interface CompareRow {
  ansatz: string;
  expressibility: number;
  entangling_capability: number;
  gradient_variance: number;
  gradient_variance_active: number | null;
  inactive_fraction: number;
  pareto: boolean;
  [key: string]: unknown;
}

const METRIC_LABELS: Record<string, string> = {
  expressibility: "Expressibility",
  entangling_capability: "Entanglement",
};

function metricSentence(rows: CompareRow[], metric: "expressibility" | "entangling_capability", lowerIsBetter: boolean, winner: (n1: string, v1: string, n2: string, v2: string) => string): string {
  const ordered = [...rows].sort((a, b) => (lowerIsBetter ? a[metric] - b[metric] : b[metric] - a[metric]));
  const [first, second] = ordered;
  const name1 = ansatzLabel(first.ansatz);
  const name2 = ansatzLabel(second.ansatz);
  const v1 = first[metric];
  const v2 = second[metric];
  const gap = Math.abs(v1 - v2);
  const label = METRIC_LABELS[metric];
  const stdKey = `${metric}_std`;
  if (stdKey in first) {
    const noise = (first[stdKey] as number) + (second[stdKey] as number);
    if (gap <= noise) {
      return `${label}: "${name1}" and "${name2}" are indistinguishable on this metric (gap ${formatMetric(gap)}, below the sum of standard deviations ${formatMetric(noise)}).`;
    }
  } else if (gap <= 0.1 * Math.abs(v1)) {
    return `${label}: the differences are of the same order as the sampling noise; rerun with several seeds.`;
  }
  return winner(name1, formatMetric(v1), name2, formatMetric(v2));
}

/**
 * Phrase de lecture du Comparateur. Un gagnant n'est désigné que si l'écart
 * avec le deuxième dépasse 10 % (une graine) ou la somme des écarts-types
 * (plusieurs graines). Chaîne vide s'il y a moins de deux circuits.
 */
export function compareSentence(rows: CompareRow[]): string {
  if (rows.length < 2) return "";
  const sentences = [
    metricSentence(rows, "expressibility", true, (n1, v1, n2, v2) => `The most expressive circuit is "${n1}" (expressibility ${v1}, vs ${v2} for "${n2}").`),
    metricSentence(rows, "entangling_capability", false, (n1, v1, n2, v2) => `The strongest entanglement is reached by "${n1}" (${v1}, vs ${v2} for "${n2}").`),
  ];
  if ("expressibility_std" in rows[0]) sentences.push("Values averaged over seeds.");
  return sentences.join(" ");
}

export const PARETO_NOTE =
  "Y axis: gradient variance averaged over active parameters only, so as not to penalise a circuit with many parameters that have no effect on the Z0 observable.";

/** Phrase du nuage de points : liste les ansatz du front de Pareto (indicateur calculé par l'API). */
export function paretoSentence(rows: CompareRow[]): string {
  if (rows.length === 0) return "";
  const quoted = rows.filter((r) => r.pareto).map((r) => `"${ansatzLabel(r.ansatz)}"`);
  const first =
    quoted.length === 1
      ? `The Pareto front contains only ${quoted[0]}.`
      : `The Pareto front contains ${quoted.slice(0, -1).join(", ")} and ${quoted[quoted.length - 1]}.`;
  return `${first} A circuit on the front is beaten by no other on both criteria (lower expressibility and higher gradient variance of the active parameters).`;
}

// ---- Plateau stérile ----

export interface Fit {
  factor_per_qubit: number | null;
  r2: number | null;
  n_points: number;
}

export const BARREN_FACTOR = 0.8;
export const BARREN_R2 = 0.9;
export const DILUTION_GAP = 0.1;
export const DILUTION_SENTENCE =
  "Part of the drop in the average over all parameters comes from parameters with no effect on the observable (dilution), not from a loss of signal.";
export const LOCAL_VS_GLOBAL_SENTENCE =
  "The circuit remains trainable with a local cost, but not with a global cost; training a QCBM on a full distribution is closer to the global case.";
export const PROPORTIONAL_LAYERS_NOTE = "In proportional mode, the number of layers equals the number of qubits.";

export function isNetDecay(fit: Fit): boolean {
  return fit.factor_per_qubit !== null && fit.r2 !== null && fit.factor_per_qubit < BARREN_FACTOR && fit.r2 > BARREN_R2;
}

export function layersLine(mode: "fixed" | "linear", layers: number): string {
  return mode === "linear" ? "Layers: equal to the number of qubits." : `Layers: ${layers} (fixed).`;
}

/** Phrase d'une étude, fondée sur les paramètres actifs, avec la mention de dilution. */
export function scalingSentence(name: string, active: Fit, all: Fit): string {
  const label = `"${ansatzLabel(name)}"`;
  if (active.factor_per_qubit === null || active.r2 === null) {
    return `${label}: insufficient data for a fit on the active parameters (${active.n_points} valid point(s), 3 needed).`;
  }
  const factor = active.factor_per_qubit;
  let sentence = `${label}, active parameters: the variance is multiplied by ${formatNumber(factor, 2)} for each added qubit (exponential fit, R² = ${formatNumber(active.r2, 3)})`;
  sentence += isNetDecay(active)
    ? "; clear exponential decay: barren plateau over this range of qubits, with this observable."
    : "; no clear exponential decay over this range.";
  // La dilution ne peut qu'accélérer la baisse de la moyenne sur tous les paramètres.
  if (all.factor_per_qubit !== null && all.factor_per_qubit < factor - DILUTION_GAP) {
    sentence += ` Over all parameters, the factor is ${formatNumber(all.factor_per_qubit, 2)}. ${DILUTION_SENTENCE}`;
  }
  return sentence;
}

/** Phrase de la comparaison coût local / coût global, sur les paramètres actifs. */
export function observablesSentence(name: string, local: Fit, global: Fit): string {
  const label = `"${ansatzLabel(name)}"`;
  if (local.factor_per_qubit === null || global.factor_per_qubit === null || local.r2 === null || global.r2 === null) {
    return `${label}: insufficient data to compare local and global costs (3 valid points needed per series).`;
  }
  const sentence = `${label}, active parameters: factor per qubit ${formatNumber(local.factor_per_qubit, 2)} with the local cost (R² = ${formatNumber(local.r2, 3)}) and ${formatNumber(global.factor_per_qubit, 2)} with the global cost (R² = ${formatNumber(global.r2, 3)}).`;
  const netLocal = isNetDecay(local);
  const netGlobal = isNetDecay(global);
  if (netGlobal && !netLocal) return `${sentence} ${LOCAL_VS_GLOBAL_SENTENCE}`;
  if (netGlobal) return `${sentence} Clear exponential decay with both costs over this range.`;
  if (netLocal) return `${sentence} Clear exponential decay with the local cost only over this range.`;
  return `${sentence} No clear exponential decay over this range, neither local nor global.`;
}

// ---- Entraînement (règle propre au web) ----

export interface DistributionMetrics {
  kl: number;
  tvd: number;
  hellinger: number;
}

export interface TrainingResult {
  history: number[];
  metrics: DistributionMetrics;
  n_parameters: number;
  n_iterations: number;
  loss: string;
  optimizer: string;
  probabilities: number[];
  // Références classiques d'au plus autant de paramètres que le circuit (les deux simples sont toujours là).
  baselines: Record<string, { probabilities: number[]; metrics: DistributionMetrics; n_parameters: number }>;
  noise?: NoiseEvaluationResult | null;
}

export const BASELINE_LABELS: Record<string, string> = {
  independent: "independent marginals",
  chow_liu: "Chow-Liu tree",
  autoregressive: "autoregressive model",
  mps: "tensor network (MPS)",
  rbm: "restricted Boltzmann machine",
  exact_table: "exact probability table",
};

export const LOSS_LABELS: Record<string, string> = { kl: "KL", mmd: "MMD", tvd: "TVD" };
export const OPTIMIZER_LABELS: Record<string, string> = { adam: "Adam", spsa: "SPSA", cobyla: "COBYLA" };

// Écart relatif sous lequel une TVD mesurée est jugée équivalente à la meilleure TVD classique (règle des 10 %).
export const RELATIVE_MARGIN = 0.1;

/**
 * Phrase factuelle : TVD atteinte par l'ansatz et comparaison avec la meilleure
 * référence classique (TVD la plus basse), avec les nombres de paramètres.
 * Règle des 10 % : mieux si TVD < 0,9 × référence, moins bien si > 1,1 ×, sinon équivalent.
 */
export function trainingSentence(result: TrainingResult, shots: number | null): string {
  const tvd = result.metrics.tvd;
  const [bestName, best] = Object.entries(result.baselines).sort(([, a], [, b]) => a.metrics.tvd - b.metrics.tvd)[0];
  const bestLabel = BASELINE_LABELS[bestName] ?? bestName;
  const opening = `After ${result.n_iterations} iterations (${LOSS_LABELS[result.loss]} loss, ${OPTIMIZER_LABELS[result.optimizer]}), the ansatz reaches a TVD of ${formatMetric(tvd)} with ${result.n_parameters} parameters.`;
  let comparison: string;
  if (tvd < (1 - RELATIVE_MARGIN) * best.metrics.tvd) {
    comparison = `It beats every classical baseline with at most ${result.n_parameters} parameters by more than 10%; the best one (${bestLabel}, ${best.n_parameters} parameters) reaches ${formatMetric(best.metrics.tvd)}.`;
  } else if (tvd > (1 + RELATIVE_MARGIN) * best.metrics.tvd) {
    comparison = `The classical baseline "${bestLabel}" does better: TVD of ${formatMetric(best.metrics.tvd)} with ${best.n_parameters} parameters, vs ${result.n_parameters} for the ansatz.`;
  } else {
    comparison = `Equivalent to the best classical baseline (gap below 10%): "${bestLabel}" reaches ${formatMetric(best.metrics.tvd)} with ${best.n_parameters} parameters, vs ${result.n_parameters} for the ansatz.`;
  }
  const scope = shots
    ? `A single initialisation, trained with ${shots} shots per evaluation; TVD computed on the exact probabilities.`
    : "A single initialisation, in exact noiseless simulation.";
  return `${opening} ${comparison} ${scope}`;
}

// ---- Bruit simulé ----

export type NoiseRates = { p1: number; p2: number; readout: number };
export type NoiseProfile = "faible" | "moyen" | "fort" | NoiseRates;
export type NoiseTopology = "line" | "ring" | "full";

/** Taux des profils nommés (copie de stochastiq.noise.PROFILES) : ordres de grandeur, pas des calibrations. */
export const NOISE_PROFILES: Record<"faible" | "moyen" | "fort", NoiseRates> = {
  faible: { p1: 1e-4, p2: 5e-4, readout: 1e-3 },
  moyen: { p1: 1e-3, p2: 5e-3, readout: 1e-2 },
  fort: { p1: 1e-2, p2: 2e-2, readout: 5e-2 },
};

export const NOISE_TOPOLOGY_LABELS: Record<NoiseTopology, string> = { line: "line", ring: "ring", full: "all-to-all" };

export const NOISE_DISCLAIMER = "Noise profiles are orders of magnitude, not calibrations of real machines.";

/** Écriture française d'un taux : « 0,001 », « 0,0005 ». */
export function formatRate(value: number): string {
  return String(value);
}

/** Libellé d'un profil : « fort » ou « personnalisé (p1 0,001 ; p2 0,01 ; lecture 0,02) ». */
export function profileLabel(profile: NoiseProfile): string {
  if (typeof profile === "string") return `"${PROFILE_NAMES[profile] ?? profile}"`;
  return `custom (p1 ${formatRate(profile.p1)}; p2 ${formatRate(profile.p2)}; readout ${formatRate(profile.readout)})`;
}

const PROFILE_NAMES: Record<string, string> = { faible: "low", moyen: "medium", fort: "high" };

export interface NoiseEvaluationResult {
  profile: NoiseProfile;
  topology: NoiseTopology;
  probabilities: number[];
  metrics: DistributionMetrics;
}

/** Phrase de l'évaluation sous bruit d'un entraînement : TVD exacte puis bruitée, mêmes paramètres appris. */
export function noiseEvaluationSentence(result: TrainingResult): string {
  const noise = result.noise!;
  return (
    `With the same learned parameters, under the ${profileLabel(noise.profile)} noise (${NOISE_TOPOLOGY_LABELS[noise.topology]} topology), ` +
    `the TVD goes from ${formatMetric(result.metrics.tvd)} to ${formatMetric(noise.metrics.tvd)}. ${NOISE_DISCLAIMER}`
  );
}

export interface NoiseTvdResult {
  mean_tvd: number;
  std_tvd: number;
  tvds: number[];
  profile: NoiseRates;
  topology: NoiseTopology;
}

/** Phrase de la carte « Dégradation sous bruit » : TVD moyenne idéal / bruité sur des paramètres aléatoires. */
export function degradationSentence(noise: NoiseTvdResult, profile: NoiseProfile): string {
  return (
    `Under the ${profileLabel(profile)} noise (${NOISE_TOPOLOGY_LABELS[noise.topology]} topology), the output deviates on average by ` +
    `${formatMetric(noise.mean_tvd)} in TVD from the ideal output (standard deviation ${formatMetric(noise.std_tvd)}, ${noise.tvds.length} random parameter sets). ` +
    NOISE_DISCLAIMER
  );
}

// ---- Axe logarithmique ----

/**
 * Puissances de dix couvrant [vmin, vmax], étendues d'une décade (côté le
 * plus proche des données) tant qu'il y en a moins de deux. Lève une erreur
 * si une borne est négative ou nulle.
 */
export function logTicks(vmin: number, vmax: number): number[] {
  if (vmin <= 0 || vmax <= 0) throw new Error("logTicks expects strictly positive values.");
  if (vmin > vmax) throw new Error("logTicks expects vmin <= vmax.");
  const loLog = Math.log10(vmin);
  const hiLog = Math.log10(vmax);
  let lo = Math.ceil(loLog - 1e-9);
  let hi = Math.floor(hiLog + 1e-9);
  while (hi - lo + 1 < 2) {
    if (loLog - (lo - 1) <= hi + 1 - hiLog) lo -= 1;
    else hi += 1;
  }
  const ticks: number[] = [];
  for (let k = lo; k <= hi; k += 1) ticks.push(Number(`1e${k}`));
  return ticks;
}

/** Étiquette d'une graduation logarithmique : « 0,01 », ou « 1e-5 » sous 0,0001. */
export function logTickLabel(value: number): string {
  if (value <= 0) return "";
  const exponent = Math.floor(Math.log10(value) + 1e-9);
  if (value < 1e-4) {
    const mantissa = Number((value / 10 ** exponent).toPrecision(2));
    return `${String(mantissa)}e${exponent}`;
  }
  return formatNumber(value, Math.max(0, -exponent));
}

// ---- Recommandation ----

export interface PredictionValue {
  value: number;
  low: number | null;
  high: number | null;
  source: "model" | "reference";
  interval_reliable: boolean;
  interval_message: string | null;
  validation_label: string;
  coverage: number;
  mae: number;
}

export interface RecommendationItem {
  key: string;
  ref: unknown;
  diagnostic: { expressibility: number; entangling_capability: number; gradient_mean_variance: number; n_parameters: number; n_two_qubit_gates: number };
  prediction: { final_tvd: PredictionValue; degradation: PredictionValue | null; noisy_tvd: { value: number; low: number | null; high: number | null; interval_reliable: boolean } | null };
  measured: { run_id: number; tvd: number; noisy_tvd: number | null } | null;
  value: number;
  low: number | null;
  high: number | null;
  source: "measured" | "measured_degradation_predicted" | "model" | "reference";
  evidence: "measured" | "interval" | "margin";
  margin: number | null;
  interval_message: string | null;
}

export interface RecommendationResult {
  n_qubits: number;
  layers: number;
  noise_profile: NoiseRates | null;
  topology: NoiseTopology;
  budget: number;
  classical: { best: string; best_tvd: number; max_parameters?: number; baselines: Record<string, { tvd: number; n_parameters: number }> };
  items: RecommendationItem[];
  decision: {
    ranking: string[];
    best: string;
    evidence: RecommendationItem["evidence"];
    indistinguishable: string[];
    verdict: "justified" | "not_justified" | "equivalent" | "probably_justified" | "probably_not_justified" | "undetermined";
    open: string[];
    to_train: string[];
    n_trainings: number;
  };
}

/** Liste française entre guillemets : « A », « A » et « B », « A », « B » et « C ». */
export function quotedList(names: string[]): string {
  const quoted = names.map((n) => `"${n}"`);
  return quoted.length <= 1 ? quoted.join("") : `${quoted.slice(0, -1).join(", ")} and ${quoted[quoted.length - 1]}`;
}

/** Libellé d'un élément de la recommandation (nom du catalogue ou ansatz personnalisé). */
export function itemLabel(item: RecommendationItem): string {
  return refLabel(item.ref);
}

/**
 * Phrases de la recommandation : indistinguables, puis verdict quantique / classique (règles calculées par l'API).
 * Une valeur mesurée n'a pas de « borne » : elle suit la règle des 10 % ; une prédiction sans intervalle
 * fiable suit une marge de deux fois l'erreur moyenne de validation (verdicts « probablement »).
 */
export function recommendationSentences(result: RecommendationResult): string[] {
  const byKey = new Map(result.items.map((item) => [item.key, item]));
  const label = (key: string) => itemLabel(byKey.get(key)!);
  const { decision, classical } = result;
  const best = byKey.get(decision.best)!;
  const name = `"${label(decision.best)}"`;
  const quantity = result.noise_profile ? "noisy TVD" : "TVD";
  const classicalParams = classical.baselines[classical.best].n_parameters;
  const classicalText = `${formatMetric(classical.best_tvd)}, ${BASELINE_LABELS[classical.best] ?? classical.best}`;
  const sentences: string[] = [];
  if (decision.indistinguishable.length > 0) {
    const names = [decision.best, ...decision.indistinguishable].map(label);
    sentences.push(`${quotedList(names)} are indistinguishable: their intervals overlap.`);
  }
  const params = `${best.diagnostic.n_parameters} parameters for the ansatz, ${classicalParams} for the baseline`;
  const margin = best.margin ?? 0;
  switch (decision.verdict) {
    case "justified":
      sentences.push(
        decision.evidence === "measured"
          ? `Quantum is justified on this problem: ${name} reaches a measured ${quantity} of ${formatMetric(best.value)}, more than 10% below the best classical TVD (${classicalText}; ${params}).`
          : `Quantum is justified on this problem: the upper bound of ${name} (${quantity} ${formatMetric(best.high)}) is below the best classical TVD (${classicalText}).`,
      );
      break;
    case "not_justified":
      sentences.push(
        decision.evidence === "measured"
          ? `Quantum is not justified: ${name} reaches a measured ${quantity} of ${formatMetric(best.value)}, more than 10% above the best classical TVD (${classicalText}; ${params}).`
          : `Quantum is not justified: the lower bound of ${name} (${quantity} ${formatMetric(best.low)}) is above the best classical TVD (${classicalText}).`,
      );
      break;
    case "equivalent":
      sentences.push(
        `Equivalent to classical (gap below 10%): quantum brings nothing on this problem. ${name} reaches a measured ${quantity} of ${formatMetric(best.value)} with ${best.diagnostic.n_parameters} parameters, the best classical baseline (${BASELINE_LABELS[classical.best] ?? classical.best}) ${formatMetric(classical.best_tvd)} with ${classicalParams} parameters.`,
      );
      break;
    case "probably_justified":
      sentences.push(
        `Quantum is probably justified on this problem: the predicted ${quantity} of ${name} (${formatMetric(best.value)}), even increased by twice the mean validation error (${formatMetric(margin)}), stays below the best classical TVD (${classicalText}).`,
      );
      break;
    case "probably_not_justified":
      sentences.push(
        `Quantum is probably not justified: the predicted ${quantity} of ${name} (${formatMetric(best.value)}), even reduced by twice the mean validation error (${formatMetric(margin)}), stays above the best classical TVD (${classicalText}).`,
      );
      break;
    default:
      sentences.push(
        decision.to_train.length > 0
          ? `Undetermined: train ${quotedList(decision.to_train.map(label))} to decide.`
          : "Undetermined: no additional training can settle it.",
      );
      if (decision.open.length > decision.to_train.length) {
        const rest = decision.open.filter((key) => !decision.to_train.includes(key));
        sentences.push(
          `${decision.open.length} untrained ansätze have an interval that contains the best classical TVD; the budget of ${result.budget} iterations allows ${decision.n_trainings} training run(s) of 200 iterations, so only the ${decision.to_train.length} best ranked are suggested. ${quotedList(rest.map(label))} remain to be separated.`,
        );
      }
  }
  return sentences;
}

export const SOURCE_LABELS: Record<RecommendationItem["source"], string> = {
  measured: "Measured training",
  measured_degradation_predicted: "Measured TVD, predicted degradation",
  model: "Prediction (model)",
  reference: "Prediction (reference)",
};
