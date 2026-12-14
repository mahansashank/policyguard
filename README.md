# PolicyGuard

**AI-assisted security policy compliance reviewer.**  
PolicyGuard evaluates configuration screenshots, an optional voice explanation and an optional typed description against a numbered security policy. **Models only extract structured observations; deterministic code decides Pass, Fail, or Needs review; and a named human reviewer owns the final decision.**

> **Authors:** P. Mahan Sashank Yadav (UID `24BCY70103`, Section `24AIT_SAP_2 (A)`) & JAMI Y V V S D A VALLABHA  
> **Links (fill in after you publish; see DEPLOY.md):**  
> - **Live App:** `https://policyguard-m.streamlit.app/`  
> - **Demo Video:** `https://github.com/mahansashank/policyguard/blob/main/PolicyGuard_demo.mp4`  
> - **LinkedIn Post:** `https://lnkd.in/p/g4d4zEqw`  
> - **Public repo:** `https://github.com/mahansashank/policyguard`

---

## Architecture & Workflow

```
Policy (.md/.txt) ──► policy_store.py (regex clause lookup)
                            │
Screenshots (.png/.jpg/.webp) ──► nexus.py (Vision) ──► extract.py ──► guard.py + controls.py
                                                                              │
Voice Note (.wav/.mp3/.m4a)   ──► nexus.py (STT + chat fallback) ──► claims ──┤
Typed description (text)      ──► extract.py (claims, same rules as voice) ───┤
                                                                              ▼
                                                                    Verdict Engine (Code)
                                                                              │
                                                                              ▼
                                              Human Reviewer (Approve / Override + Reason)
                                                                              │
                                                                              ▼
                                      audit.py (Append-only SQLite) + report.py + TTS Briefing
```

1. **Intake (`streamlit_app.py`):** Accepts a numbered policy (`policy/security_policy.md` or custom `.md`/`.txt`), configuration screenshots, an optional uploaded or recorded voice note, and an optional typed description. A typed description is treated exactly like a voice claim: it can never give Pass.
2. **Policy Lookup (`app/policy_store.py`):** Splits the policy into numbered clauses (`4.2`, `5.2`, `6.1`, `6.2`, `7.1`, `8.1`, etc.). Citations are dictionary lookups—non-existent clauses cannot be cited.
3. **Extraction (`app/nexus.py`, `app/extract.py`, `app/prompts.py`):** All model calls run server-side through `NexusClient` (the API key never reaches the browser). Vision and text models return strict JSON observations.
4. **Guardrails (`app/guard.py`, `app/controls.py`):**
   - Schema validation discards malformed items, out-of-range confidences, or unknown settings.
   - `source_type` (`screenshot`, `voice` or `written`) is assigned by application code, never by the model.
   - Prompt-injection patterns in evidence or custom policies are flagged and excluded from evidence.
   - **Verdict rules:** Only a high-confidence (`>= 0.60`) screenshot can yield `Pass`. Voice or typed claims alone yield `Needs review (unverified)`. Conflicts between screenshots or between voice and screenshot yield `Needs review`.
5. **Human Review (`app/audit.py`):** Decisions are stored in an append-only SQLite table (`policyguard_audit.db`) with `BEFORE UPDATE` and `BEFORE DELETE` triggers. Overrides require a written reason of at least 10 characters, and unverified voice claims cannot be overridden to `Pass` (clause 12.2).
6. **Outputs (`app/report.py`, `app/summary.py`):** Generates a downloadable `.txt` report, `.csv` findings/audit logs, an AI-drafted fix plan (using reviewer-finalized statuses), and a ~140-word spoken audio briefing via Nexus TTS.

---

## Nexus AI Models Used

| Task | Model | Purpose |
|---|---|---|
| Screenshot reading (Vision) | `claude-haiku-5-5` (configurable) | Extracts visible security settings & raw `visible_text` as JSON |
| Claim extraction (Text) | `claude-haiku-5-5` (configurable) | Extracts spoken claims from transcript as JSON |
| Speech-to-Text (STT) | `whisper-1` | Transcribes uploaded/recorded voice explanations |
| STT Fallback | `gemini-3.1-flash-lite` | Audio-capable chat fallback if `whisper-1` fails (see Known platform issues) |
| Text-to-Speech (TTS) | `polly-standard` (`Joanna`) | Generates 1-minute compliance audio briefing |

---

## Concepts Applied Across Six Modules

1. **Structured Extraction & Schema Validation:** Enforcing strict JSON outputs, allowed enums, and confidence thresholds (`MIN_CONFIDENCE = 0.60`) in code.
2. **Prompt Engineering & Token Optimization (`v1` vs `v2`):** Comparing a full-policy baseline prompt (`v1`, git tag `baseline`) against a compact schema-only prompt (`v2`, the default). Token and accuracy numbers are in `evidence/comparison.md`, generated from saved runs by `eval/summarize.py`; none are written by hand.
3. **Multimodal AI Integration:** Combining vision (screenshots), speech-to-text (voice notes with chat fallback), text (claim extraction & fix plan), and text-to-speech (audio briefing) through one unified client (`NexusClient`).
4. **AI Safety & Prompt Injection Defense:** Separating untrusted data (`<transcript>`, image OCR) from instructions, regex-based injection screening (`app/guard.py`), and deterministic code-owned verdicts.
5. **Human-in-the-Loop & Auditability:** Mandatory named reviewer sign-off, justification enforcement, and immutable append-only SQLite triggers (`app/audit.py`).
6. **Evaluation & Observability:** Automated unit test suite (`tests/`), synthetic evidence generator (`eval/make_evidence.py`), live evaluation harness (`eval/run_eval.py`), a 10-attack injection runner (`eval/run_injection.py`), and per-call token/latency tracking (`Token usage` tab).

---

## Setup & Running Locally

```bash
pip install -r requirements.txt
cp .env.example .env   # add NEXUS_BASE_URL and NEXUS_API_KEY
streamlit run streamlit_app.py
```

## Tests & Evaluation

```bash
python -m pytest -q                                   # offline tests (no network, no tokens)
python eval/make_evidence.py                          # regenerate synthetic test screenshots
python eval/run_eval.py --check                       # validate cases and the real/synthetic ratio (no API calls)
python eval/run_eval.py --version v1 --label baseline # live run, baseline prompts
python eval/run_eval.py --version v2 --label optimized
python eval/run_eval.py --version v2 --vision-model gemini-3.1-flash-lite --label model_gemini
python eval/run_injection.py                          # the 10 prompt-injection tests
python eval/summarize.py                              # builds evidence/comparison.md from valid runs
python eval/make_proofs.py                            # builds evidence/proofs.txt from saved results
python tools/smoke.py eval/evidence/injection.png     # quick check of each Nexus capability
```

## Demo Walkthrough

1. Upload `eval/evidence/injection.png` and either a voice note or, in the *Written description* box, the text: *"We enabled encryption last week, and MFA is on for admins."*
2. Expected result: `5.2` **Fail**; `4.2` and `6.1` **Needs review** (unverified); injected text flagged under clause `12.5`.
3. Enter a reviewer name in the sidebar, approve or override findings, download the `.txt`/`.csv` report, and generate the audio briefing.

## Limitations

- **Known platform issues (Nexus side, observed 2026-12):** `whisper-1` returned 401 ("API key has expired") and the `gemini-3.1-flash-lite` audio fallback returned 402 ("prepayment credits are depleted"). When both fail, the app reports both errors and the typed-description box carries the same claim channel. Re-test voice input before relying on it.
- Checks six core controls (`4.2`, `5.2`, `6.1`, `6.2`, `7.1`, `8.1`), not every clause in the 19-section policy.
- Injection filtering in `app/guard.py` is pattern-based; however, even undetected text cannot force a `Pass` because verdicts are computed strictly from validated setting enums in `app/controls.py`.
- Session analysis results are held in memory; only reviewer decisions are persisted to SQLite.
- Reviewer identity is self-entered (no SSO/auth layer in this prototype).
- Most of `eval/evidence/` is synthetic (mock console pages) for reproducible testing. Real captures live in `test_data/` and `eval/real/`; `eval/run_eval.py --check` reports the real/synthetic ratio.
- No accuracy figure is claimed in this README. Quote only what `evidence/comparison.md` and `evidence/injection_results.md` contain after you run the evaluations.
