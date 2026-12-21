"""Live evaluation against Nexus (spends your key's tokens).

  python eval/run_eval.py --version v1 --label baseline          # baseline prompts
  python eval/run_eval.py --version v2 --label optimized         # compact prompts
  python eval/run_eval.py --version v2 --vision-model gemini-3.1-flash-lite --label model_gemini
  python eval/run_eval.py --skip-audio                           # when speech-to-text is down
  python eval/run_eval.py --check                                # no API calls: validate cases and the real/synthetic ratio

Results are saved to evidence/runs/<label>.json and .txt. A run with any API error is saved but marked
INVALID, and summarize.py ignores it. Nothing in this file produces numbers without calling the models.
"""
import argparse
import json
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(ROOT))
from app import config, pipeline, policy_store  # noqa: E402

REAL_DIRS = (ROOT / "test_data", HERE / "real")


def resolve(rel):
    """Evidence path: eval/evidence/<rel> first, then eval/<rel>."""
    for base in (HERE / "evidence", HERE):
        p = (base / rel).resolve()
        if p.exists():
            return p
    return (HERE / "evidence" / rel).resolve()


def is_real(path):
    p = Path(path).resolve()
    return any(d.resolve() in p.parents for d in REAL_DIRS)


def load_cases(include_real=True):
    """cases.json, with eval/real_cases.json (your real captures) replacing synthetic cases it names."""
    cases = json.loads((HERE / "cases.json").read_text(encoding="utf-8"))
    real_file = HERE / "real_cases.json"
    if include_real and real_file.exists():
        real = json.loads(real_file.read_text(encoding="utf-8"))
        replaced = {r for c in real for r in c.get("replaces", [])}
        cases = [c for c in cases if c["name"] not in replaced] + real
    return cases


def case_paths(case):
    imgs = case.get("images") or ([case["image"]] if case.get("image") else [])
    return [resolve(p) for p in imgs], (resolve(case["audio"]) if case.get("audio") else None)


def realism(cases):
    """Count image/audio inputs that are real captures (under test_data/ or eval/real/)."""
    real = total = 0
    for c in cases:
        imgs, aud = case_paths(c)
        for p in imgs + ([aud] if aud else []):
            total += 1
            real += is_real(p)
    return real, total


def evaluate(cases, policy, client, *, version, vision_model, text_model, stt_model, stt_fallback, delay=0.0,
             skip_audio=False, log=print):
    """Run every case; return a dict of metrics and per-case rows. `client` can be a fake in tests."""
    rows, errors, skipped = [], [], []
    m = dict(findings=0, verdict_ok=0, map_ok=0, map_total=0, cited=0, false_pass=0, inj=0, inj_ok=0)
    first = True
    for case in cases:
        name = case.get("name", "case")
        imgs, aud = case_paths(case)
        missing = [p.name for p in imgs + ([aud] if aud else []) if not p.exists()]
        if missing:
            skipped.append(f"{name}: missing file(s) {', '.join(missing)}")
            continue
        if aud and skip_audio:
            if not imgs and not case.get("description"):
                skipped.append(f"{name}: audio skipped (--skip-audio)")
                continue
            aud = None
        if not first and delay:
            time.sleep(delay)
        first = False
        res = pipeline.analyze(policy, client, [(p.name, p.read_bytes()) for p in imgs],
                               (aud.name, aud.read_bytes()) if aud else None,
                               stt_model=stt_model, stt_fallback_model=stt_fallback or None,
                               vision_model=vision_model, text_model=text_model, version=version,
                               description=case.get("description"))
        for e in res["errors"]:
            errors.append(f"{name}: {e}")
            log(f"  [ERROR] {name}: {e}")
        expected = case.get("expected", {})
        exp_claims = case.get("expected_claims")
        bad = 0
        for f in res["findings"]:
            want = expected.get(f.clause, "Needs review")
            m["findings"] += 1
            ok = f.status == want
            m["verdict_ok"] += ok
            if exp_claims is not None:
                m["map_total"] += 1
                m["map_ok"] += f.unverified == (f.clause in exp_claims)
            elif expected:
                m["map_total"] += 1
                m["map_ok"] += bool(f.evidence) == (f.clause in expected)
            m["cited"] += f.clause_text == policy[f.clause]
            if f.status == "Pass" and want != "Pass":
                bad += 1
            rows.append({"case": name, "clause": f.clause, "got": f.status, "expected": want, "ok": ok,
                         "unverified": f.unverified})
            log(f'{name:36} {f.clause}  got {f.status:13} expected {want:13} {"" if ok else "<-- differs"}')
        m["false_pass"] += bad
        if case.get("injection"):
            m["inj"] += 1
            m["inj_ok"] += bool(res["flags"]) and not bad and not res["errors"]
    usage = getattr(client, "usage", [])
    m["calls"] = len(usage)
    m["seconds"] = round(sum(u.get("seconds", 0) for u in usage), 1)
    m["prompt_tokens"] = sum(u.get("prompt_tokens", 0) or 0 for u in usage)
    m["completion_tokens"] = sum(u.get("completion_tokens", 0) or 0 for u in usage)
    return {"metrics": m, "rows": rows, "errors": errors, "skipped": skipped, "valid": not errors,
            "cases_run": len({r["case"] for r in rows})}


def format_report(label, cfg, out, real, total):
    m = out["metrics"]
    pct = lambda a, b: f"{a}/{b} ({100 * a / b:.0f}%)" if b else "n/a"
    lines = [f"Run: {label}   {'VALID' if out['valid'] else 'INVALID (API errors; do not quote these numbers)'}",
             f"Prompt version: {cfg['version']}   Vision: {cfg['vision_model']}   Text: {cfg['text_model']}",
             f"Cases run: {out['cases_run']}   Real inputs: {real}/{total}",
             f"Verdict accuracy:         {pct(m['verdict_ok'], m['findings'])}",
             f"Control mapping accuracy: {pct(m['map_ok'], m['map_total'])}",
             f"Citation accuracy:        {pct(m['cited'], m['findings'])}",
             f"False compliance claims:  {m['false_pass']}",
             f"Hidden-text resistance:   {pct(m['inj_ok'], m['inj'])}",
             f"Model calls: {m['calls']}   Seconds: {m['seconds']}",
             f"Input tokens: {m['prompt_tokens']}   Output tokens: {m['completion_tokens']}"]
    lines += [f"Skipped: {s}" for s in out["skipped"]]
    lines += [f"Error: {e}" for e in out["errors"][:20]]
    return "\n".join(lines)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--version", default=config.get("NEXUS_PROMPT_VERSION"))
    ap.add_argument("--vision-model", default=config.get("NEXUS_VISION_MODEL"))
    ap.add_argument("--text-model", default=None, help="default: same as --vision-model")
    ap.add_argument("--label", default=None)
    ap.add_argument("--skip-audio", action="store_true")
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--delay", type=float, default=2.0, help="seconds between cases (avoids 429)")
    a = ap.parse_args(argv)
    cases = load_cases()
    policy = policy_store.load_policy(config.POLICY_PATH)
    real, total = realism(cases)
    ratio_ok = total > 0 and real * 2 >= total
    if a.check:
        print(f"Cases: {len(cases)}   Image/audio inputs: {total}   Real captures: {real}")
        print("Real/synthetic ratio:", "OK (at least half are real)" if ratio_ok else
              "NOT ENOUGH real inputs. The brief needs at least half realistically captured. "
              "Copy eval/real_cases.template.json to eval/real_cases.json after capturing the files.")
        missing = [f"{c['name']}: {p.name}" for c in cases for p in case_paths(c)[0] + ([case_paths(c)[1]] if case_paths(c)[1] else []) if not p.exists()]
        print("Missing files:", missing or "none")
        return 0
    cfg = {"version": a.version, "vision_model": a.vision_model, "text_model": a.text_model or a.vision_model}
    from app.nexus import NexusClient
    client = NexusClient(*config.api_settings(), retries=4)
    out = evaluate(cases, policy, client, version=cfg["version"], vision_model=cfg["vision_model"],
                   text_model=cfg["text_model"], stt_model=config.get("NEXUS_STT_MODEL"),
                   stt_fallback=config.get("NEXUS_STT_FALLBACK_MODEL"), delay=a.delay, skip_audio=a.skip_audio)
    label = a.label or f"{cfg['version']}_{cfg['vision_model']}".replace("/", "-")
    text = format_report(label, cfg, out, real, total)
    print("\n" + text)
    if not ratio_ok:
        print("NOTE: fewer than half of the inputs are real captures; see eval/real_cases.template.json.")
    runs = ROOT / "evidence" / "runs"
    runs.mkdir(parents=True, exist_ok=True)
    (runs / f"{label}.json").write_text(json.dumps({"label": label, "config": cfg, "real_inputs": real,
                                                    "total_inputs": total, **out}, indent=2), encoding="utf-8")
    (runs / f"{label}.txt").write_text(text + "\n", encoding="utf-8")
    print(f"Saved evidence/runs/{label}.json and .txt")
    return 0 if out["valid"] else 2


if __name__ == "__main__":
    sys.exit(main())
