// Conseiller StochastiQ : l'entreprise décrit son problème en français, le conseiller
// en extrait le nombre de variables, la forme de la distribution, les machines visées
// et la priorité (qualité ou coût), puis interroge le moteur local (API StochastiQ) :
// création du problème, recommandation V0, front qualité / coût et verdict.
// Sans moteur joignable, il répond avec la règle générale issue de la validation.
{
  const log = document.getElementById("chat-log");
  const form = document.getElementById("chat-form");
  const input = document.getElementById("chat-input");
  const chips = document.getElementById("chat-chips");
  const status = document.getElementById("chat-status");

  const NUMBERS = { un: 1, une: 1, deux: 2, trois: 3, quatre: 4, cinq: 5, six: 6, sept: 7, huit: 8, neuf: 9, dix: 10, onze: 11, douze: 12, quinze: 15, vingt: 20, trente: 30, cinquante: 50, cent: 100 };
  const UNITS = "variables?|bits?|qubits?|dimensions?|features?|caract[ée]ristiques?|actifs?|capteurs?|colonnes?|pixels?|param[eè]tres?|facteurs?|indicateurs?|attributs?";
  const SHAPES = [
    ["bars_and_stripes", /bars|stripes|barres|rayures|image|pixel|motif/i, "motifs de type barres et rayures"],
    ["ising_boltzmann", /ising|spin|corr[ée]l|interaction|r[ée]seau|voisin|d[ée]pendan|magn[ée]t/i, "variables corrélées (modèle d'Ising)"],
    ["bimodal", /bimodal|deux (pics|modes|bosses|populations|r[ée]gimes|groupes)|m[ée]lange|multimodal|plusieurs (pics|modes)/i, "distribution à deux modes"],
    ["lognormal", /log-?normal|prix|rendement|asym[ée]tr|queue|sinistre|revenu|montant|positive|skew/i, "distribution asymétrique (log-normale)"],
    ["uniform", /uniforme|[ée]quiprobable/i, "distribution uniforme"],
    ["gaussian", /gauss|normale|cloche|sym[ée]trique|bruit de mesure|moyenne/i, "distribution en cloche (gaussienne)"],
  ];
  const MACHINES = [
    ["ibm_heron_like", /ibm|heron/i, "type IBM Heron"],
    ["ionq_aria_like", /ionq|aria|ions? pi[ée]g/i, "type IonQ Aria"],
    ["iqm_garnet_like", /iqm|garnet/i, "type IQM Garnet"],
    ["rigetti_ankaa_like", /rigetti|ankaa/i, "type Rigetti Ankaa"],
  ];
  const CHOICES = { classical: "Restez en classique", simulator: "QCBM sur simulateur", quantum_hardware: "QCBM sur machine quantique" };
  const state = { n: null, dist: null, machines: [], preference: 0.5, tolerance: 0.1, asked: null };
  let session = null;
  let api = null;

  // ---- Affichage ----
  const el = (tag, cls, text) => { const e = document.createElement(tag); if (cls) e.className = cls; if (text !== undefined) e.textContent = text; return e; };
  const scroll = () => { log.scrollTop = log.scrollHeight; };
  const user = (text) => { log.append(el("div", "msg me", text)); scroll(); };
  const bot = (...parts) => { const m = el("div", "msg bot"); parts.forEach((p) => m.append(typeof p === "string" ? el("p", "", p) : p)); log.append(m); scroll(); return m; };
  const step = (text) => { const s = el("div", "step", "▸ " + text); log.append(s); scroll(); return s; };
  const setChips = (list) => {
    chips.replaceChildren(...list.map(([label, action]) => { const b = el("button", "chip", label); b.type = "button"; b.addEventListener("click", action); return b; }));
  };
  const say = (text) => { user(text); handle(text); };
  const fr = (v, d = 3) => (v === null || v === undefined || !isFinite(v) ? "n/a" : Number(v).toFixed(d).replace(".", ","));

  // ---- Compréhension du message ----
  function parse(text) {
    const t = text.toLowerCase();
    const found = {};
    const re = new RegExp(`(\\d+|${Object.keys(NUMBERS).join("|")})\\s*(?:${UNITS})`, "i");
    const m = t.match(re);
    if (m) found.n = /^\d+$/.test(m[1]) ? Number(m[1]) : NUMBERS[m[1]];
    else if (state.asked === "n") { const k = t.match(/\d+/) || t.match(new RegExp(Object.keys(NUMBERS).join("|"))); if (k) found.n = /^\d+$/.test(k[0]) ? Number(k[0]) : NUMBERS[k[0]]; }
    if (/2\s*[x×]\s*2/.test(t)) found.n = 4;
    if (/2\s*[x×]\s*3|3\s*[x×]\s*2/.test(t)) found.n = 6;
    const shape = SHAPES.find(([, r]) => r.test(t));
    if (shape) found.dist = shape[0];
    const machines = /toutes les machines|tous les fabricants/.test(t) ? MACHINES.map((x) => x[0]) : MACHINES.filter(([, r]) => r.test(t)).map((x) => x[0]);
    if (machines.length) found.machines = machines;
    else if (/machine|qpu|mat[ée]riel|ordinateur quantique|hardware/.test(t) && !/sans machine/.test(t)) found.machines = ["ibm_heron_like", "ionq_aria_like"];
    if (/co[uû]t|budget|[ée]conom|pas cher|moins cher|limit[ée]|serr[ée]/.test(t)) found.preference = 0.85;
    if (/pr[ée]cis|qualit[ée]|performance|fid[ée]lit[ée]|meilleur r[ée]sultat|exigeant/.test(t)) found.preference = 0.1;
    const tol = t.match(/(\d+(?:[.,]\d+)?)\s*%/);
    if (tol) found.tolerance = Math.min(1, Number(tol[1].replace(",", ".")) / 100);
    return found;
  }

  function handle(text) {
    if (/^(recommencer|nouveau probl[eè]me|reset)/i.test(text.trim())) return reset();
    Object.assign(state, parse(text));
    if (state.n !== null && state.n > 8) {
      bot(`${state.n} variables, c'est au-delà de ce que le prototype simule exactement (8 qubits au plus).`,
        "C'est justement la taille à partir de laquelle une machine quantique pourrait devenir intéressante : nous la traitons en pilote. En attendant, je peux analyser une version réduite à 8 variables.");
      state.asked = "n";
      return setChips([["Analyser avec 8 variables", () => say("8 variables")], ["Nouveau problème", reset]]);
    }
    if (state.n !== null && state.n < 2) { state.n = null; }
    if (!state.dist) {
      state.asked = "dist";
      bot("Quelle forme a votre distribution ? Une cloche, deux modes, une forme asymétrique, des variables corrélées entre elles… Décrivez-la avec vos mots.");
      return setChips(SHAPES.map(([id, , label]) => [label[0].toUpperCase() + label.slice(1), () => say(label)]));
    }
    if (state.dist === "bars_and_stripes" && ![4, 6].includes(state.n)) {
      state.n = state.n === null || state.n < 5 ? 4 : 6;
      bot(`Les motifs barres et rayures existent sur des grilles 2×2 ou 2×3 : je prends ${state.n} pixels.`);
    }
    if (state.n === null) {
      state.asked = "n";
      bot("Combien de variables binaires (ou de bits après discrétisation) décrivent votre problème ? Le prototype va de 2 à 8.");
      return setChips([3, 4, 5, 6, 8].map((k) => [`${k} variables`, () => say(`${k} variables`)]));
    }
    state.asked = null;
    analyse();
  }

  // ---- Moteur local ----
  async function findApi() {
    const param = new URLSearchParams(location.search).get("api");
    for (const base of [param, "http://localhost:8002", "http://localhost:8000"].filter(Boolean)) {
      try {
        const r = await fetch(`${base}/local/session`, { method: "POST" });
        if (r.ok) { session = await r.json(); return base; }
      } catch { /* moteur absent à cette adresse */ }
    }
    return null;
  }

  async function call(path, body) {
    const r = await fetch(api + path, { method: "POST", headers: { "Content-Type": "application/json", Authorization: `Bearer ${session.access_token}` }, body: JSON.stringify(body) });
    const data = await r.json().catch(() => ({}));
    if (!r.ok) throw new Error(typeof data.detail === "string" ? data.detail : `Erreur ${r.status}`);
    return data;
  }

  async function analyse() {
    const label = SHAPES.find(([id]) => id === state.dist)[2];
    const machines = state.machines.map((id) => MACHINES.find(([m]) => m === id)[2]);
    bot(`Compris : ${label}, ${state.n} variables${machines.length ? `, machines ${machines.join(" et ")}` : ", simulateur seulement"}, priorité ${state.preference > 0.6 ? "au coût" : state.preference < 0.4 ? "à la qualité" : "équilibrée"}, tolérance ${Math.round(state.tolerance * 100)} %.`);
    setChips([]);
    if (!api) { const s = step("connexion au moteur local…"); api = await findApi(); s.remove(); }
    if (!api) return offline();
    try {
      step(`problème créé : ${label}, ${state.n} qubits`);
      const problem = await call(`/projects/${session.project_id}/problems`, { name: `Conseiller : ${label} (${state.n} variables)`.slice(0, 120), reference: { distribution: state.dist, n_qubits: state.n, seed: state.dist === "ising_boltzmann" ? 0 : undefined } });
      const backends = state.machines.map((id) => `fiche:${id}`);
      step("recherche des distributions voisines dans la base de benchmarks…");
      const res = await call(`/projects/${session.project_id}/recommend`, {
        problem_id: problem.id, engine: "v0", backend: backends[0] || "simulateur_ideal", compare_backends: backends.slice(1),
        preference: state.preference, tolerance: state.tolerance, uncertainty_threshold: 0.1, n_proposals: 3,
      });
      answer(res);
    } catch (error) {
      bot(`Le moteur a refusé la demande : ${error.message}`);
      setChips([["Nouveau problème", reset]]);
    }
  }

  function answer(res) {
    const rec = res.recommendation, t = res.tradeoff, d = t.decision;
    step(`${res.base_rows ?? "?"} benchmarks comparés · moteur V0 (plus proches voisins)`);
    const verdict = el("div", "verdict");
    verdict.append(el("strong", "", d ? CHOICES[d.choice] : "Pas de verdict"), el("p", "", d ? d.explanation : "La base ne contient pas de configuration comparable."));
    const parts = [verdict];
    if (rec.status === "insufficient_data") {
      parts.push(el("p", "", rec.message), el("p", "dim", "Votre distribution ressemble peu à celles de la base : un benchmark sur vos données donnerait une réponse fiable."));
    } else if (rec.config) {
      const c = rec.config;
      const where = state.machines.length ? "sur la première machine citée, avec son bruit" : "en simulation";
      const intro = d && d.choice === "classical" ? "Si vous voulez quand même essayer un QCBM : " : "Configuration conseillée : ";
      parts.push(el("p", "", `${intro}ansatz ${c.ansatz}, ${c.layers} couche(s), perte ${String(c.loss).toUpperCase()}, optimiseur ${c.optimizer}. Qualité attendue ${where} : TVD ${fr(rec.predicted.tvd)} ± ${fr(rec.uncertainty)}.`));
    }
    if (t.chosen && t.chosen.config.backend !== "simulateur_ideal") {
      const cost = t.chosen.cost;
      parts.push(el("p", "", `Sur machine, le meilleur compromis pour votre priorité serait ${t.chosen.label} sur ${t.chosen.backend_label} : TVD ${fr(t.chosen.tvd)}, environ ${cost.money === null ? "n/a" : Math.round(cost.money)} € et ${cost.qpu_s === null ? "n/a" : Math.round(cost.qpu_s)} s de temps machine par entraînement.`));
      parts.push(el("p", "dim", "Machines simulées d'après des fiches génériques : ordres de grandeur, pas des devis."));
    }
    if (d) parts.push(el("p", "dim", `Meilleure méthode classique : ${d.classical.name}, TVD ${fr(d.classical.tvd)}.`));
    bot(...parts);
    const more = [];
    more.push(state.preference > 0.6 ? ["Et si je privilégie la qualité ?", () => say("je privilégie la qualité")] : ["Et si mon budget est serré ?", () => say("mon budget est serré, je privilégie le coût")]);
    if (state.machines.length < 2) more.push(["Comparer IBM et IonQ", () => say("comparer sur IBM et IonQ")]);
    more.push(["Tolérance 30 %", () => say("tolérance 30 %")], ["Nouveau problème", reset]);
    setChips(more);
  }

  function offline() {
    bot(
      "Le moteur local ne répond pas : voici la règle générale issue de notre validation (6 300 entraînements, 50 distributions).",
      `À ${state.n} variables, une simulation exacte sur un ordinateur portable suffit : une machine bruitée ferait moins bien, pour un coût réel. Configuration de départ : ansatz data_reuploading, 3 couches, perte KL, optimiseur Adam ; en essayant les 6 configurations que propose le moteur, on trouve la meilleure dans 84 % des cas.`,
      el("p", "dim", "Pour une réponse chiffrée sur votre cas, lancez le moteur : uvicorn stochastiq_api.main:app --port 8002 (depuis le dossier api)."),
    );
    setChips([["Réessayer", () => { api = null; analyse(); }], ["Nouveau problème", reset]]);
  }

  function reset() {
    Object.assign(state, { n: null, dist: null, machines: [], preference: 0.5, tolerance: 0.1, asked: null });
    bot("Décrivez votre problème avec vos mots : ce que vous modélisez, combien de variables, la forme des données, les machines qui vous intéressent et votre priorité, qualité ou coût.");
    setChips([
      ["Rendements de 6 actifs, distribution asymétrique, budget serré", () => say("Nous modélisons les rendements de 6 actifs, la distribution est asymétrique et notre budget est serré.")],
      ["5 capteurs corrélés, meilleure qualité possible sur IBM", () => say("Nous avons 5 capteurs corrélés entre eux et voulons la meilleure qualité possible, sur une machine IBM.")],
      ["Deux populations de clients, 4 variables", () => say("Nos clients forment deux populations distinctes, décrites par 4 variables binaires.")],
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
  findApi().then((base) => { api = base; status.textContent = base ? "moteur local connecté" : "moteur local hors ligne"; status.classList.toggle("on", Boolean(base)); });
  reset();
}
