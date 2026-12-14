"""Fige les réponses du conseiller pour la démo du site (site/demo.html).

Cas d'usage : pricing Monte Carlo, log-normale de référence de 3 à 6 qubits, 4 profils de machines,
tolérance 10 %, priorité « qualité » (0) et « coût » (1). Pour chaque taille, un problème temporaire
est créé dans le projet local, recommandé (moteur V0) puis supprimé.

Usage (API locale lancée, mode local) :
    python scripts/build_site_demo.py --api http://localhost:8000
"""

import argparse
import datetime
import json
import urllib.request
from pathlib import Path

BACKENDS = ["fiche:ibm_heron_like", "fiche:ionq_aria_like", "fiche:iqm_garnet_like", "fiche:rigetti_ankaa_like"]
OUT = Path(__file__).resolve().parents[1] / "site" / "data" / "demo" / "monte-carlo.js"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--api", default="http://localhost:8000")
    parser.add_argument("--tolerance", type=float, default=0.1)
    args = parser.parse_args()

    def req(path, body=None, method="POST", token=None):
        headers = {"Content-Type": "application/json", **({"Authorization": f"Bearer {token}"} if token else {})}
        data = None if body is None else json.dumps(body).encode()
        with urllib.request.urlopen(urllib.request.Request(args.api + path, data=data, method=method, headers=headers)) as f:
            text = f.read()
            return json.loads(text) if text else None

    session = req("/local/session")
    token, project = session["access_token"], session["project_id"]

    def recommend(n, preference):
        problem = req(f"/projects/{project}/problems", {"name": f"Site demo: lognormal ({n} qubits)", "reference": {"distribution": "lognormal", "n_qubits": n}}, token=token)
        try:
            return req(f"/projects/{project}/recommend", {
                "problem_id": problem["id"], "engine": "v0", "backend": BACKENDS[0], "compare_backends": BACKENDS[1:],
                "preference": preference, "tolerance": args.tolerance, "n_proposals": 3,
            }, token=token)
        finally:
            req(f"/projects/{project}/problems/{problem['id']}", method="DELETE", token=token)

    key = lambda p: (p["config"]["ansatz"], p["config"]["layers"], p["config"]["backend"])
    cases = {}
    for n in (3, 4, 5, 6):
        runs = {name: recommend(n, pref) for name, pref in (("quality", 0.0), ("budget", 1.0))}
        first, t = runs["quality"], runs["quality"]["tradeoff"]
        keys = [key(p) for p in t["points"]]
        assert keys == [key(p) for p in runs["budget"]["tradeoff"]["points"]], "the points must not depend on the priority"
        r, d = first["recommendation"], t["decision"]
        shortlist = [{"ansatz": r["config"]["ansatz"], "layers": r["config"]["layers"], "tvd": round(r["predicted"]["tvd"], 4), "unc": round(r["uncertainty"], 4), "source": "average rank"}]
        shortlist += [{"ansatz": a["config"]["ansatz"], "layers": a["config"]["layers"], "tvd": round(a["tvd"], 4), "unc": round(a["uncertainty"], 4), "source": a["support"]["source"]} for a in r["alternatives"][:2]]
        cases[str(n)] = {
            "base_rows": first["base_rows"],
            "neighbours": r["justification"][1] if len(r["justification"]) > 1 else "",
            "decision": {"choice": d["choice"], "explanation": d["explanation"], "classical": {"name": d["classical"]["name"], "tvd": round(d["classical"]["tvd"], 4)},
                         "simulator_tvd": round(d["simulator_tvd"], 4), "gain_vs_classical": round(d["gain_vs_classical"], 3)},
            "shortlist": shortlist,
            "points": [{"label": p["label"], "ansatz": p["config"]["ansatz"], "layers": p["config"]["layers"], "backend": p["backend_label"],
                        "tvd": round(p["tvd"], 4), "unc": round(p["uncertainty"], 4),
                        "eur": None if p["cost"]["money"] is None else round(p["cost"]["money"], 2),
                        "qpu_s": None if p["cost"]["qpu_s"] is None else round(p["cost"]["qpu_s"], 1),
                        "evals": p["cost"]["evaluations"], "front": p["on_front"]} for p in t["points"]],
            "chosen": {name: keys.index(key(run["tradeoff"]["chosen"])) for name, run in runs.items()},
        }
        print(f"{n} qubits: {d['choice']}, chosen {cases[str(n)]['chosen']}")
    data = {"generated": datetime.date.today().isoformat(), "engine": "v0", "tolerance": args.tolerance, "shots": 1000, "cases": cases}
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(
        "// Réponses du moteur V0 pour la démo Monte Carlo (log-normale, 3 à 6 qubits, 4 profils de machines),\n"
        "// figées ici pour que la page fonctionne sans serveur. Régénérer : python scripts/build_site_demo.py\n"
        f"window.DEMO_DATA = {json.dumps(data, separators=(',', ':'), ensure_ascii=False)};\n",
        encoding="utf-8",
    )
    print(f"written {OUT}")


if __name__ == "__main__":
    main()
