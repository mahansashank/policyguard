# Submission checklist (honest status)

Done in this package (verified by offline tests, `python -m pytest -q`):
- [x] App, verdict rules, injection defences, audit log, report, audio briefing code, typed-description channel
- [x] 17 test cases with expected results written in `eval/cases.json` (before any run); 10 injection tests in `eval/injection_cases.json`
- [x] Evaluation, injection and summary scripts; harness itself tested with simulated models
- [x] README, DESIGN.md, PROMPTS.md, AI_USAGE.md, DEPLOY.md, CAPTURE_GUIDE.md
- [x] Draft slides (7) and one-page write-up (they show RESULTS PENDING until you run the evaluations)
- [x] LinkedIn post draft (`LINKEDIN_POST.md`)

Only you can do these (see CAPTURE_GUIDE.md and DEPLOY.md):
- [ ] Rotate the Nexus key if a zip containing it was ever shared; keep `.env` local
- [ ] Ask the coordinators about `whisper-1` 401 and the Gemini fallback 402 (voice input is blocked on the platform until fixed)
- [ ] Capture real inputs into `eval/real/`, create `eval/real_cases.json`, `python eval/run_eval.py --check` says OK
- [ ] Run: baseline (v1), optimized (v2), second model, injection tests, then `summarize.py` and `make_proofs.py`
- [ ] Take the proof screenshots listed in CAPTURE_GUIDE.md (hide personal info)
- [ ] git commit, tag `baseline`, push to a public GitHub repo (check `.env` is not included)
- [ ] Deploy on Streamlit Community Cloud, add the URL to README
- [ ] Record the demo video (max 3 min) and post on LinkedIn (tag Navigate Labs, Chandigarh University, AIT/CSE); add links to README
- [ ] Add up to 5 conversation links in AI_USAGE.md
- [ ] Rerun `python docs/build_submission.py` after results and links are in; export slides/PDF if needed
- [ ] Be able to explain every file (the viva)

Mentor approval of DESIGN.md: your decision; not required by this package.
