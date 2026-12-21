"""Étude « Go / No-Go quantique » : rapport exportable (HTML, PDF) et modèle classique livré.

C'est le livrable de la piste A de ``docs/PISTES.md``. Le script lance le moteur
StochastiQ (l'API en mémoire, sur une base SQLite temporaire : la base de
l'utilisateur n'est pas touchée) sur une distribution :

1. recommandation V0 sur simulateur idéal (configuration QCBM, verdict de tolérance) ;
2. recommandation sur les machines demandées (fiches génériques : qualité bruitée, coût, temps machine) ;
3. entraînement réel de la configuration conseillée, avec les références classiques à budget égal ;
4. lecture des données de validation (``data/validation``) et des régimes (``data/exploration/regimes``).

Avec ``--samples`` (échantillons bruts du client, une colonne par variable), une
part des échantillons est mise de côté avant tout apprentissage (``--holdout``,
30 % par défaut) : les erreurs et le verdict sont mesurés sur cette partie de test,
en moyenne sur ``--splits`` partages aléatoires (5 par défaut, chaque modèle réentraîné
sur chacun : comptez une à deux minutes de plus à 6 qubits).

Il écrit dans ``--out`` (chiffres et rendu : ``stochastiq_api.study``, textes en anglais ;
l'application produit les mêmes documents) :

- ``summary.html`` / ``summary.pdf`` : synthèse d'une page A4, pour décider en une minute ;
- ``report.html`` / ``report.pdf`` : rapport complet et structuré (couverture, synthèse,
  six sections, graphiques SVG intégrés) ;
  les PDF sont imprimés par Chrome ou Edge sans interface (si l'un des deux est trouvé) ;
- ``model.json`` : le modèle classique livré (table des probabilités, poids pour une RBM) ;
- ``study.json`` : les sorties brutes du moteur, pour la reproductibilité.

Exemples (depuis la racine du dépôt, venv actif ; environ une minute) :

    python scripts/build_study.py --out studies/sample-lognormal-6
    python scripts/build_study.py --csv mes_probas.csv --title "Claim sizes" --client "ACME" --out studies/acme
    python scripts/build_study.py --samples jours.csv --ranges="-6:6;-3:3" --qubits 6 --holdout 0.3 --out studies/acme
    python scripts/build_study.py --from-json studies/sample-lognormal-6/study.json   # rendu seul, sans relancer le moteur
"""

import argparse
import json
import shutil
import subprocess
import sys
import tempfile
import time
from datetime import datetime, timezone
from pathlib import Path

from fastapi.testclient import TestClient

from stochastiq import __version__ as LIB_VERSION

from stochastiq_api.config import Settings
from stochastiq_api.main import create_app

from stochastiq_api.study import render_study, to_jsonable
from stochastiq_api.study.report import FAMILY_TITLES

ROOT = Path(__file__).resolve().parents[1]
GRID_CSV = ROOT / "data" / "results_grid.csv"
DATA = ROOT / "data"
VALIDATION = DATA / "validation" / "summary.json"
# ---------------------------------------------------------------- moteur


def parse_ranges(text: str | None) -> list[list[float]]:
    """« min:max;min:max » : un intervalle par variable, dans l'ordre des colonnes."""
    if not text:
        sys.exit("--samples demande --ranges, un intervalle min:max par variable (par exemple \"-6:6;-3:3\").")
    try:
        return [[float(v) for v in part.split(":")] for part in text.split(";")]
    except ValueError:
        sys.exit(f"--ranges illisible : {text!r} (attendu : \"min:max;min:max\").")


def check(response, expected: int = 200) -> dict:
    if response.status_code != expected:
        sys.exit(f"Erreur {response.status_code} sur {response.request.url} : {response.text[:400]}")
    return response.json()


def run_engine(args) -> dict:
    """Toutes les sorties du moteur pour l'étude, par l'API en mémoire (base temporaire)."""
    tmp = Path(tempfile.mkdtemp(prefix="stochastiq-study-"))
    settings = Settings(
        database_url=f"sqlite:///{(tmp / 'study.db').as_posix()}",
        local_mode=True,
        models_dir=str(ROOT / "api" / "models"),
        benchmarks_seed_csv=str(GRID_CSV),
        validation_summary=str(VALIDATION),
        # Outil interne : les études d'exemple ne passent pas par la licence d'un client.
        licence_required=False,
    )
    out: dict = {"machines": args.machines, "tolerance": args.tolerance, "preference": args.preference, "seed": args.seed}
    with TestClient(create_app(settings)) as client:
        session = check(client.post("/local/session"))
        headers = {"Authorization": f"Bearer {session['access_token']}"}
        pid = session["project_id"]
        if args.samples:
            content = Path(args.samples).read_text(encoding="utf-8")
            body = {"name": args.title or Path(args.samples).stem, "format": "samples", "content": content, "n_qubits": args.qubits,
                    "ranges": parse_ranges(args.ranges), "encoding": args.encoding, "holdout": args.holdout or None}
            problem = check(client.post(f"/projects/{pid}/problems/csv", json=body, headers=headers), 201)
        elif args.csv:
            content = Path(args.csv).read_text(encoding="utf-8")
            body = {"name": args.title or Path(args.csv).stem, "format": "probabilities", "content": content}
            problem = check(client.post(f"/projects/{pid}/problems/csv", json=body, headers=headers), 201)
        else:
            body = {"name": args.title or FAMILY_TITLES.get(args.distribution, args.distribution), "reference": {"distribution": args.distribution, "n_qubits": args.qubits}}
            problem = check(client.post(f"/projects/{pid}/problems", json=body, headers=headers), 201)
        out["problem"] = problem
        common = {"problem_id": problem["id"], "engine": "v0", "preference": args.preference, "tolerance": args.tolerance, "uncertainty_threshold": 0.1, "n_proposals": 3}
        print("Recommandation sur simulateur idéal...")
        out["ideal"] = check(client.post(f"/projects/{pid}/recommend", json=common, headers=headers))
        if args.machines:
            print(f"Recommandation sur {', '.join(args.machines)}...")
            backends = [f"fiche:{m}" for m in args.machines]
            body = {**common, "backend": backends[0], "compare_backends": backends[1:]}
            out["hardware"] = check(client.post(f"/projects/{pid}/recommend", json=body, headers=headers))
        config = out["ideal"]["recommendation"].get("config")
        if config:
            params = {"problem_id": problem["id"], "ansatz": config["ansatz"], "layers": config["layers"], "loss": config["loss"], "optimizer": config["optimizer"], "max_iter": args.max_iter, "seed": args.seed}
            if args.samples and args.holdout and args.splits > 1:
                params["resplits"] = args.splits - 1  # partages supplémentaires, réentraînés dans le même run
            print(f"Entraînement de {config['ansatz']}, {config['layers']} couche(s), {args.max_iter} itérations...")
            created = check(client.post(f"/projects/{pid}/runs", json={"kind": "training", "params": params}, headers=headers), 202)
            deadline = time.monotonic() + 900
            while time.monotonic() < deadline:
                run = check(client.get(f"/projects/{pid}/runs/{created['id']}", headers=headers))
                if run["status"] in ("done", "failed"):
                    break
                time.sleep(1)
            if run["status"] != "done":
                sys.exit(f"Échec de l'entraînement : {run.get('error') or run['status']}")
            out["training"] = {"params": params, "result": run["result"]}
    shutil.rmtree(tmp, ignore_errors=True)
    return out


# ---------------------------------------------------------------- sorties


def browsers() -> list[str]:
    """Chrome d'abord : Edge sans interface peut ne rien écrire (stratégies d'entreprise), sans code d'erreur."""
    names = [shutil.which(n) for n in ("google-chrome", "chromium", "chromium-browser", "chrome", "msedge")]
    candidates = [
        r"C:\Program Files\Google\Chrome\Application\chrome.exe",
        r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
        "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
        *[n for n in names if n],
        r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
        r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
    ]
    return [c for c in dict.fromkeys(candidates) if Path(c).is_file()]


def print_pdf(html_path: Path, pdf_path: Path) -> bool:
    """Impression A4 par un navigateur sans interface ; essaie chaque navigateur trouvé."""
    pdf_path = pdf_path.resolve()
    pdf_path.unlink(missing_ok=True)
    for browser in browsers():
        with tempfile.TemporaryDirectory() as profile:
            command = [
                browser, "--headless=new", "--disable-gpu", "--no-first-run", f"--user-data-dir={profile}",
                "--no-pdf-header-footer", f"--print-to-pdf={pdf_path}", html_path.resolve().as_uri(),
            ]
            subprocess.run(command, check=False, capture_output=True, timeout=120)
        if pdf_path.is_file() and pdf_path.stat().st_size > 0:
            return True
    print("Aucun navigateur n'a produit le PDF : ouvrir report.html et l'imprimer en PDF.")
    return False


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--distribution", default="lognormal", help="distribution de référence (défaut : lognormal)")
    parser.add_argument("--qubits", type=int, default=6, help="nombre de variables binaires (défaut : 6)")
    parser.add_argument("--csv", help="données du client : CSV « chaîne de bits,probabilité » (remplace --distribution)")
    parser.add_argument("--samples", help="données du client : échantillons bruts, une colonne par variable (remplace --distribution)")
    parser.add_argument("--ranges", help="avec --samples : un intervalle min:max par variable, séparés par « ; »")
    parser.add_argument("--encoding", choices=("binary", "gray"), default="binary", help="avec --samples : codage des niveaux")
    parser.add_argument("--splits", type=int, default=5, help="avec --samples et --holdout : nombre de partages aléatoires (1 à 10), erreurs moyennées")
    parser.add_argument("--holdout", type=float, default=0.3, help="avec --samples : part mise de côté pour le test (0,1 à 0,5 ; 0 : aucune)")
    parser.add_argument("--example-data", action="store_true", help="données illustratives (générées) : le rapport le dit")
    parser.add_argument("--title", help="titre de l'étude (défaut : selon la famille de la distribution)")
    parser.add_argument("--client", help="nom du client, en en-tête")
    parser.add_argument("--machines", nargs="*", default=["ibm_heron_like", "ionq_aria_like"], help="fiches matériel comparées (aucune : simulateur seul)")
    parser.add_argument("--tolerance", type=float, default=0.1, help="gain minimal du quantique pour le conseiller (défaut : 0,1)")
    parser.add_argument("--preference", type=float, default=0.5, help="0 qualité, 1 coût (défaut : 0,5)")
    parser.add_argument("--max-iter", type=int, default=200, help="itérations de l'entraînement de vérification (défaut : 200)")
    parser.add_argument("--seed", type=int, default=0)
    parser.add_argument("--out", default="studies/sample-lognormal-6", help="dossier de sortie")
    parser.add_argument("--no-pdf", action="store_true", help="ne pas imprimer les PDF")
    parser.add_argument("--from-json", help="study.json d'une étude déjà faite : refait seulement les rapports (dans son dossier, sauf --out explicite)")
    args = parser.parse_args()
    if not 1 <= args.splits <= 10:
        parser.error("--splits : de 1 à 10.")

    fresh = not args.from_json
    if args.from_json:
        # Rendu seul : sorties brutes et réglages de l'étude d'origine, dossier de sortie au choix.
        source = Path(args.from_json)
        study = json.loads(source.read_text(encoding="utf-8"))
        engine, meta = study["engine"], study["meta"]
        out_dir = args.out if "--out" in sys.argv else str(source.parent)
        no_pdf = args.no_pdf
        args = argparse.Namespace(**{**study["settings"], "out": out_dir, "no_pdf": no_pdf})
        elapsed = meta["elapsed_s"]
    else:
        start = time.perf_counter()
        engine = run_engine(args)
        elapsed = time.perf_counter() - start
        now = datetime.now(timezone.utc).astimezone()
        slug = "samples" if args.samples else "client" if args.csv else f"{args.distribution}-{args.qubits}"
        command = "python scripts/build_study.py " + " ".join(sys.argv[1:]) if sys.argv[1:] else "python scripts/build_study.py"
        meta = {"study_id": f"SQ-{now:%Y%m%d}-{slug}", "date": f"{now:%d %B %Y}", "timestamp": now.isoformat(timespec="seconds"), "elapsed_s": elapsed, "command": command}

    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    # Rendu : des échantillons du client sont des données du client (pas une étude exemple sur une distribution de référence).
    study_docs = render_study(engine, {**vars(args), "csv": args.csv or getattr(args, "samples", None)}, meta, DATA)
    pages = {"summary": study_docs["summary_html"], "report": study_docs["report_html"]}
    for name, page in pages.items():
        (out / f"{name}.html").write_text(page, encoding="utf-8")
    if study_docs["model"]:
        (out / "model.json").write_text(json.dumps(study_docs["model"], indent=1), encoding="utf-8")
    verdict = study_docs["verdict"]
    if fresh:
        study = {"meta": meta, "library_version": LIB_VERSION, "settings": vars(args), "verdict": verdict, "engine": engine}
        (out / "study.json").write_text(json.dumps(to_jsonable(study), indent=1), encoding="utf-8")
    elif list(study.get("verdict") or []) != list(verdict):
        # Rendu seul avec une analyse corrigée : le verdict enregistré suit celui des rapports.
        study["verdict"] = list(verdict)
        (out / "study.json").write_text(json.dumps(to_jsonable(study), indent=1), encoding="utf-8")
        print("study.json : verdict mis à jour.")
    print(f"Verdict : {verdict[0]} ({verdict[1]})")
    for name in pages:
        print(f"{name.capitalize()} : {out / (name + '.html')}")
        if not args.no_pdf and print_pdf(out / f"{name}.html", out / f"{name}.pdf"):
            print(f"PDF : {out / (name + '.pdf')}")
    print(f"Durée : {elapsed:.0f} s")


if __name__ == "__main__":
    main()
