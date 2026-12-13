# Deploying PolicyGuard (Streamlit Community Cloud, free)

You need a public GitHub repo and a Streamlit Community Cloud account (sign in with GitHub).

## 1. Make the repo safe and push it
```bash
cd policyguard
git init
git add .
git status            # check: .env must NOT be listed; *.db must NOT be listed
git commit -m "Baseline: v1 full-policy prompts"
git tag baseline      # the brief requires this tag for the token comparison
git branch -M main
git remote add origin https://github.com/<you>/policyguard.git
git push -u origin main --tags
```
`.gitignore` already excludes `.env` and `*.db`. If `git status` ever shows `.env`, stop and fix that before pushing.
The baseline tag should point at a commit that still uses prompt v1. The default in `app/config.py` is v2, so to make
the `baseline` tag meaningful, either run the baseline evaluation with `--version v1` (this works at any commit), or
temporarily set `"NEXUS_PROMPT_VERSION": "v1"` before the first commit, tag it, then change it back and commit again.

## 2. Create the app
1. share.streamlit.io, **Create app**, pick the repo, branch `main`, main file `streamlit_app.py`.
2. **Advanced settings > Secrets**, paste (with your real key; this box is private):
```toml
NEXUS_API_KEY = "your-key"
NEXUS_BASE_URL = "https://nexusapi.navigatelabs.ai"
```
Streamlit exposes secrets as environment variables, which is what `app/config.py` reads.
3. Deploy, open the URL, and test with `eval/evidence/injection.png`.
4. Put the URL in `README.md` (and in the slides, write-up and LinkedIn post).

## Things to know
- The audit log is SQLite on the server's disk. On Streamlit Cloud it is erased when the app restarts. That is fine for a demo (the decisions are also in the downloadable CSV and report) but not for production; say so in the demo.
- Rotate the key after the assignment is graded. Never put it in the repo, in screenshots or in chat.
- If the Nexus key has a rate limit, run the live demo once beforehand and keep to a few uploads.
