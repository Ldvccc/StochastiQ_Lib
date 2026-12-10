// StochastiQ advisor: a company describes its problem in plain English (French also works),
// the advisor extracts the number of variables, the shape of the distribution, the target
// machines and the priority (quality or cost), then queries the local engine (StochastiQ API):
// problem creation, V0 recommendation, quality / cost front and verdict. The temporary problem
// is deleted once the answer is in, so the demo workspace stays clean.
// Engine addresses come from config.js (local ports, or the api. subdomain in production).
// Without a reachable engine, it answers with the general rule from the validation.
{
  const log = document.getElementById("chat-log");
  const form = document.getElementById("chat-form");
  const input = document.getElementById("chat-input");
  const chips = document.getElementById("chat-chips");
  const status = document.getElementById("chat-status");

  const NUMBERS = {
    one: 1, two: 2, three: 3, four: 4, five: 5, six: 6, seven: 7, eight: 8, nine: 9, ten: 10, eleven: 11, twelve: 12, fifteen: 15, twenty: 20, thirty: 30, fifty: 50, hundred: 100,
    un: 1, une: 1, deux: 2, trois: 3, quatre: 4, cinq: 5, sept: 7, huit: 8, neuf: 9, dix: 10, onze: 11, douze: 12, quinze: 15, vingt: 20, trente: 30, cinquante: 50, cent: 100,
  };
  const UNITS = "variables?|bits?|qubits?|dimensions?|features?|assets?|sensors?|columns?|pixels?|parameters?|factors?|indicators?|attributes?|caract[ée]ristiques?|actifs?|capteurs?|colonnes?|param[eè]tres?|facteurs?|indicateurs?|attributs?";
  const SHAPES = [
    ["bars_and_stripes", /bars|stripes|barres|rayures|image|pixel|pattern|motif/i, "bars-and-stripes patterns"],
    ["ising_boltzmann", /ising|spin|correlat|corr[ée]l|interact|network|r[ée]seau|neighbo|voisin|dependen|d[ée]pendan|magnet|magn[ée]t/i, "correlated variables (Ising model)"],
    ["bimodal", /bimodal|two (distinct |separate |different )?(peaks|modes|humps|populations|regimes|groups|clusters|segments)|deux (pics|modes|bosses|populations|r[ée]gimes|groupes)|mixture|m[ée]lange|multimodal|several (peaks|modes)|plusieurs (pics|modes)/i, "two-mode distribution"],
    ["lognormal", /log-?normal|price|prix|return|rendement|asymmetr|asym[ée]tr|skew|tail|queue|claim|sinistre|income|revenu|amount|montant|positive/i, "skewed distribution (log-normal)"],
    ["uniform", /uniform|equiprobable|[ée]quiprobable/i, "uniform distribution"],
    ["gaussian", /gauss|normal|bell|cloche|symmetric|sym[ée]trique|measurement noise|bruit de mesure|mean|moyenne/i, "bell-shaped distribution (Gaussian)"],
  ];
  const MACHINES = [
    ["ibm_heron_like", /ibm|heron/i, "IBM Heron-like"],
    ["ionq_aria_like", /ionq|aria|trapped ions?|ions? pi[ée]g/i, "IonQ Aria-like"],
    ["iqm_garnet_like", /iqm|garnet/i, "IQM Garnet-like"],
    ["rigetti_ankaa_like", /rigetti|ankaa/i, "Rigetti Ankaa-like"],
  ];
  const CHOICES = { classical: "Stay classical", simulator: "QCBM on a simulator", quantum_hardware: "QCBM on quantum hardware" };
  const state = { n: null, dist: null, machines: [], preference: 0.5, tolerance: 0.1, asked: null };
  let session = null;
  let api = null;

  // ---- Display ----
  const el = (tag, cls, text) => { const e = document.createElement(tag); if (cls) e.className = cls; if (text !== undefined) e.textContent = text; return e; };
  const scroll = () => { log.scrollTop = log.scrollHeight; };
  const user = (text) => { log.append(el("div", "msg me", text)); scroll(); };
  const bot = (...parts) => { const m = el("div", "msg bot"); parts.forEach((p) => m.append(typeof p === "string" ? el("p", "", p) : p)); log.append(m); scroll(); return m; };
  const step = (text) => { const s = el("div", "step", "▸ " + text); log.append(s); scroll(); return s; };
  const setChips = (list) => {
    chips.replaceChildren(...list.map(([label, action]) => { const b = el("button", "chip", label); b.type = "button"; b.addEventListener("click", action); return b; }));
  };
  const say = (text) => { user(text); handle(text); };
  const num = (v, d = 3) => (v === null || v === undefined || !isFinite(v) ? "n/a" : Number(v).toFixed(d));

  // ---- Understanding the message ----
  function parse(text) {
    const t = text.toLowerCase();
    const found = {};
    const words = Object.keys(NUMBERS).join("|");
    const re = new RegExp(`\\b(\\d+|${words})\\s*(?:binary\\s+|binaires?\\s+)?(?:${UNITS})`, "i");
    const m = t.match(re);
    if (m) found.n = /^\d+$/.test(m[1]) ? Number(m[1]) : NUMBERS[m[1]];
    else if (state.asked === "n") { const k = t.match(/\d+/) || t.match(new RegExp(`\\b(${words})\\b`)); if (k) found.n = /^\d+$/.test(k[0]) ? Number(k[0]) : NUMBERS[k[0]]; }
    if (/2\s*[x×]\s*2/.test(t)) found.n = 4;
    if (/2\s*[x×]\s*3|3\s*[x×]\s*2/.test(t)) found.n = 6;
    const shape = SHAPES.find(([, r]) => r.test(t));
    if (shape) found.dist = shape[0];
    const machines = /all (the )?machines|all (the )?vendors|every vendor|toutes les machines|tous les fabricants/.test(t) ? MACHINES.map((x) => x[0]) : MACHINES.filter(([, r]) => r.test(t)).map((x) => x[0]);
    if (machines.length) found.machines = machines;
    else if (/machine|qpu|hardware|quantum computer|mat[ée]riel|ordinateur quantique/.test(t) && !/no machine|without (a )?machine|sans machine/.test(t)) found.machines = ["ibm_heron_like", "ionq_aria_like"];
    if (/cost|budget|cheap|afford|save money|tight|limited|co[uû]t|[ée]conom|pas cher|serr[ée]/.test(t)) found.preference = 0.85;
    if (/accura|precis|quality|performance|fidelity|best result|demanding|pr[ée]cis|qualit[ée]|fid[ée]lit[ée]|meilleur r[ée]sultat|exigeant/.test(t)) found.preference = 0.1;
    const tol = t.match(/(\d+(?:[.,]\d+)?)\s*%/);
    if (tol) found.tolerance = Math.min(1, Number(tol[1].replace(",", ".")) / 100);
    return found;
  }

  function handle(text) {
    if (/^(start over|restart|new problem|reset|recommencer|nouveau probl[eè]me)/i.test(text.trim())) return reset();
    Object.assign(state, parse(text));
    if (state.n !== null && state.n > 8) {
      bot(`${state.n} variables are beyond what the prototype simulates exactly (8 qubits at most).`,
        "That is precisely the size from which a quantum machine could become worthwhile: we handle it as a pilot. Meanwhile, I can analyse a version reduced to 8 variables.");
      state.asked = "n";
      return setChips([["Analyse with 8 variables", () => say("8 variables")], ["New problem", reset]]);
    }
    if (state.n !== null && state.n < 2) { state.n = null; }
    if (!state.dist) {
      state.asked = "dist";
      bot("What shape does your distribution have? A bell curve, two modes, a skewed shape, variables correlated with each other… Describe it in your own words.");
      return setChips(SHAPES.map(([id, , label]) => [label[0].toUpperCase() + label.slice(1), () => say(label)]));
    }
    if (state.dist === "bars_and_stripes" && ![4, 6].includes(state.n)) {
      state.n = state.n === null || state.n < 5 ? 4 : 6;
      bot(`Bars-and-stripes patterns exist on 2×2 or 2×3 grids: I'll use ${state.n} pixels.`);
    }
    if (state.n === null) {
      state.asked = "n";
      bot("How many binary variables (or bits after discretisation) describe your problem? The prototype handles 2 to 8.");
      return setChips([3, 4, 5, 6, 8].map((k) => [`${k} variables`, () => say(`${k} variables`)]));
    }
    state.asked = null;
    analyse();
  }

  // ---- Engine ----
  async function findApi() {
    const param = new URLSearchParams(location.search).get("api");
    const known = (window.STOCHASTIQ && window.STOCHASTIQ.api) || ["http://localhost:8002", "http://localhost:8000"];
    for (const base of [param, ...known].filter(Boolean)) {
      try {
        const r = await fetch(`${base}/local/session`, { method: "POST" });
        if (r.ok) { session = await r.json(); return base; }
      } catch { /* no engine at this address */ }
    }
    return null;
  }

  async function call(path, body, method = "POST") {
    const r = await fetch(api + path, { method, headers: { "Content-Type": "application/json", Authorization: `Bearer ${session.access_token}` }, body: body === undefined ? undefined : JSON.stringify(body) });
    if (r.status === 204) return null;
    const data = await r.json().catch(() => ({}));
    if (!r.ok) throw new Error(typeof data.detail === "string" ? data.detail : `Error ${r.status}`);
    return data;
  }

  async function analyse() {
    const label = SHAPES.find(([id]) => id === state.dist)[2];
    const machines = state.machines.map((id) => MACHINES.find(([m]) => m === id)[2]);
    bot(`Got it: ${label}, ${state.n} variables${machines.length ? `, machines: ${machines.join(" and ")}` : ", simulator only"}, priority ${state.preference > 0.6 ? "on cost" : state.preference < 0.4 ? "on quality" : "balanced"}, tolerance ${Math.round(state.tolerance * 100)}%.`);
    setChips([]);
    if (!api) { const s = step("connecting to the engine…"); api = await findApi(); s.remove(); }
    if (!api) return offline();
    let problem = null;
    try {
      step(`problem created: ${label}, ${state.n} qubits`);
      problem = await call(`/projects/${session.project_id}/problems`, { name: `Advisor: ${label} (${state.n} variables)`.slice(0, 120), reference: { distribution: state.dist, n_qubits: state.n, seed: state.dist === "ising_boltzmann" ? 0 : undefined } });
      const backends = state.machines.map((id) => `fiche:${id}`);
      step("searching the benchmark database for similar distributions…");
      const res = await call(`/projects/${session.project_id}/recommend`, {
        problem_id: problem.id, engine: "v0", backend: backends[0] || "simulateur_ideal", compare_backends: backends.slice(1),
        preference: state.preference, tolerance: state.tolerance, uncertainty_threshold: 0.1, n_proposals: 3,
      });
      answer(res);
    } catch (error) {
      bot(`The engine rejected the request: ${error.message}`);
      setChips([["New problem", reset]]);
    } finally {
      if (problem) call(`/projects/${session.project_id}/problems/${problem.id}`, undefined, "DELETE").catch(() => {});
    }
  }

  function answer(res) {
    const rec = res.recommendation, t = res.tradeoff, d = t.decision;
    step(`${res.base_rows ?? "?"} benchmarks compared · V0 engine (best average rank, then same size)`);
    const verdict = el("div", "verdict");
    verdict.append(el("strong", "", d ? CHOICES[d.choice] : "No verdict"), el("p", "", d ? d.explanation : "The database holds no comparable configuration."));
    const parts = [verdict];
    if (rec.status === "insufficient_data") {
      parts.push(el("p", "", rec.message), el("p", "dim", "Your distribution looks little like those in the database: a benchmark on your data would give a reliable answer."));
    } else if (rec.config) {
      const c = rec.config;
      const where = state.machines.length ? "on the first machine mentioned, with its noise" : "in simulation";
      const intro = d && d.choice === "classical" ? "If you still want to try a QCBM: " : "Recommended configuration: ";
      parts.push(el("p", "", `${intro}ansatz ${c.ansatz}, ${c.layers} layer(s), ${String(c.loss).toUpperCase()} loss, ${c.optimizer} optimizer. Expected quality ${where}: TVD ${num(rec.predicted.tvd)} ± ${num(rec.uncertainty)}.`));
    }
    if (t.chosen && t.chosen.config.backend !== "simulateur_ideal") {
      const cost = t.chosen.cost;
      parts.push(el("p", "", `On hardware, the best trade-off for your priority would be ${t.chosen.label} on ${t.chosen.backend_label}: TVD ${num(t.chosen.tvd)}, about €${cost.money === null ? "n/a" : Math.round(cost.money)} and ${cost.qpu_s === null ? "n/a" : Math.round(cost.qpu_s)} s of machine time per training run.`));
      parts.push(el("p", "dim", "Machines simulated from generic spec sheets: orders of magnitude, not quotes."));
    }
    if (d) parts.push(el("p", "dim", `Best classical method: ${d.classical.name}, TVD ${num(d.classical.tvd)}.`));
    bot(...parts);
    const more = [];
    more.push(state.preference > 0.6 ? ["What if I favour quality?", () => say("I favour quality")] : ["What if my budget is tight?", () => say("my budget is tight, I favour cost")]);
    if (state.machines.length < 2) more.push(["Compare IBM and IonQ", () => say("compare on IBM and IonQ")]);
    more.push(["Tolerance 30%", () => say("tolerance 30%")], ["New problem", reset]);
    setChips(more);
  }

  function offline() {
    // Site seul (config.js, GitHub Pages) : pas de moteur en ligne, la règle générale et un renvoi vers Contact.
    const siteOnly = Boolean(window.STOCHASTIQ && window.STOCHASTIQ.siteOnly);
    bot(
      siteOnly
        ? "Here is the general rule from our validation (6,300 training runs, 50 distributions)."
        : "The engine is not responding: here is the general rule from our validation (6,300 training runs, 50 distributions).",
      `At ${state.n} variables, an exact simulation on a laptop is enough: a noisy machine would do worse, at a real cost. Starting configuration: data_reuploading ansatz, 3 layers, KL loss, Adam optimizer; by trying the 6 configurations the engine suggests, you find the best one in 88% of cases.`,
      el("p", "dim", siteOnly
        ? "For a benchmark on your own data, get in touch: we run the engine on your case."
        : window.STOCHASTIQ && !window.STOCHASTIQ.local ? "The online demo engine is temporarily unavailable: please try again in a few minutes." : "For a quantified answer on your case, start the engine: uvicorn stochastiq_api.main:app --port 8002 (from the api folder)."),
    );
    setChips(siteOnly
      ? [["Get in touch", () => { location.href = "contact.html"; }], ["New problem", reset]]
      : [["Retry", () => { api = null; analyse(); }], ["New problem", reset]]);
  }

  function reset() {
    Object.assign(state, { n: null, dist: null, machines: [], preference: 0.5, tolerance: 0.1, asked: null });
    bot("Describe your problem in your own words: what you are modelling, how many variables, the shape of the data, the machines you are interested in and your priority, quality or cost.");
    setChips([
      ["Returns of 6 assets, skewed distribution, tight budget", () => say("We model the returns of 6 assets, the distribution is skewed and our budget is tight.")],
      ["5 correlated sensors, best possible quality on IBM", () => say("We have 5 sensors correlated with each other and want the best possible quality, on an IBM machine.")],
      ["Two customer populations, 4 variables", () => say("Our customers form two distinct populations, described by 4 binary variables.")],
    ]);
  }

  form.addEventListener("submit", (e) => {
    e.preventDefault();
    const text = input.value.trim();
    if (!text) return;
    input.value = "";
    say(text);
  });
  input.addEventListener("keydown", (e) => { if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); form.requestSubmit(); } });
  findApi().then((base) => { api = base; status.textContent = base ? "engine connected" : "engine offline"; status.classList.toggle("on", Boolean(base)); });
  reset();
}
