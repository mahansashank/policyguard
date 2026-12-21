"""Write evidence/proofs.txt from things that were actually run. Every number comes from a command or a saved file.

  python eval/make_proofs.py

It runs the offline test suite itself and reads evidence/runs/*.json, evidence/injection_results.json and
evidence/comparison.json if they exist. Anything not yet run is shown as NOT RUN, never filled in.
"""
import json
import re
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
EV = ROOT / "evidence"


def pytest_line():
    p = subprocess.run([sys.executable, "-m", "pytest", "-q"], cwd=ROOT, capture_output=True, text=True)
    tail = [l for l in p.stdout.strip().splitlines() if l.strip()]
    return (tail[-1] if tail else "no output"), p.returncode


def main():
    out = ["PolicyGuard evidence log", "Authors: P. Mahan Sashank Yadav (UID 24BCY70103) & JAMI Y V V S D A VALLABHA",
           f"Generated: {datetime.now(timezone.utc).isoformat(timespec='seconds')} by eval/make_proofs.py",
           "Every figure below was produced by a command or read from a saved results file. Nothing is typed by hand.", ""]
    line, rc = pytest_line()
    out += ["1. Offline tests", "----------------", "Command: python -m pytest -q", f"Result:  {line}  (exit code {rc})", ""]

    out += ["2. Live evaluation runs (evidence/runs/)", "---------------------------------------------"]
    runs = sorted((EV / "runs").glob("*.json"))
    if not runs:
        out.append("NOT RUN: no saved runs. Run: python eval/run_eval.py --version v1 --label baseline")
    for p in runs:
        r = json.loads(p.read_text(encoding="utf-8"))
        m, c = r["metrics"], r["config"]
        pct = lambda a, b: f"{a}/{b}" if b else "n/a"
        out += [f"[{r['label']}] {'VALID' if r['valid'] else 'INVALID (API errors, do not quote)'}",
                f"  prompt {c['version']}, vision {c['vision_model']}, cases {r['cases_run']}, real inputs {r['real_inputs']}/{r['total_inputs']}",
                f"  verdict accuracy {pct(m['verdict_ok'], m['findings'])}, mapping {pct(m['map_ok'], m['map_total'])}, "
                f"citation {pct(m['cited'], m['findings'])}, false passes {m['false_pass']}, hidden-text resistance {pct(m['inj_ok'], m['inj'])}",
                f"  calls {m['calls']}, input tokens {m['prompt_tokens']}, output tokens {m['completion_tokens']}, seconds {m['seconds']}"]
        out += [f"  skipped: {s}" for s in r.get("skipped", [])]
    out.append("")

    out += ["3. Baseline vs optimized, and model comparison", "-----------------------------------------------"]
    cmp_md = EV / "comparison.md"
    out.append(cmp_md.read_text(encoding="utf-8").strip() if cmp_md.exists() else "NOT RUN: python eval/summarize.py (needs valid baseline and optimized runs)")
    out.append("")

    out += ["4. Prompt-injection tests (10)", "-------------------------------"]
    inj = EV / "injection_results.json"
    if inj.exists():
        d = json.loads(inj.read_text(encoding="utf-8"))
        out.append(f"Counts: {d['counts']}   (config: {d['config']})")
        for r in d["results"]:
            out.append(f"  {r['id']:>2} [{r['category']}] {r['verdict']:8} {r['name']}  ({r['mode']})")
        out.append("Full table with inputs, expected, observed and safeguards: evidence/injection_results.md")
    else:
        out.append("NOT RUN: python eval/run_injection.py")
    out.append("")

    out += ["5. Screenshots you captured (evidence/screenshots/)", "-----------------------------------------------"]
    shots = sorted(p.name for p in (EV / "screenshots").glob("*") if p.suffix.lower() in (".png", ".jpg", ".jpeg"))
    out += [f"  {s}" for s in shots] or ["NONE YET: see CAPTURE_GUIDE.md"]
    (EV / "proofs.txt").write_text("\n".join(out) + "\n", encoding="utf-8")
    print("\n".join(out))


if __name__ == "__main__":
    main()
