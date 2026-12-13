"""PolicyGuard: Streamlit app.

All Nexus calls happen on the server (app/nexus.py); the key never reaches the browser.
Every AI finding is a draft: a named human reviewer owns the final decision.
"""
import html
import re

import pandas as pd
import streamlit as st

from app import audit, config, controls, guard, pipeline, policy_store, report, summary, theme
from app.nexus import NexusClient, NexusError

# ---------------- Page config ----------------
st.set_page_config(
    page_title="PolicyGuard | Security policy compliance",
    page_icon="🛡️",
    layout="wide",
    initial_sidebar_state="expanded",
)

ICON = {"Pass": "🟢", "Fail": "🔴", "Needs review": "🟠"}
COLOR = {"Pass": "#22a45d", "Fail": "#e5484d", "Needs review": "#e0902a"}
STATUS_ORDER = ["Fail", "Needs review", "Pass"]
ACCENT = "#4f8cff"

# ---------------- Styling ----------------
# Fonts are applied to text elements only. Streamlit draws its icons with the
# Material Symbols font, so those elements are explicitly excluded below.
st.markdown(
    """
<style>
@import url('https://fonts.googleapis.com/css2?family=IBM+Plex+Sans:wght@400;500;600;700&family=IBM+Plex+Mono:wght@400;500&display=swap');

.stApp, .stApp p, .stApp label, .stApp li, .stApp h1, .stApp h2, .stApp h3, .stApp h4,
.stApp input, .stApp textarea, .stApp button, .stApp td, .stApp th, .stApp a,
.stApp [data-baseweb="select"] div {
    font-family: 'IBM Plex Sans', system-ui, -apple-system, 'Segoe UI', sans-serif;
}
.stApp code, .stApp pre { font-family: 'IBM Plex Mono', ui-monospace, monospace; }
.stApp [data-testid="stIconMaterial"],
.stApp [class*="material-symbols"],
.stApp .material-icons {
    font-family: 'Material Symbols Rounded', 'Material Icons' !important;
}

.block-container { padding-top: 2.2rem; max-width: 1280px; }
h1, h2, h3 { letter-spacing: -0.01em; }

/* ---------- Header ---------- */
.pg-hero {
    background: #0e1a2b; border: 1px solid #1c2c44; border-radius: 16px;
    padding: 1.7rem 2rem 1.4rem 2rem; margin-bottom: 1.5rem; color: #e6edf6;
}
.pg-hero-top { display: flex; justify-content: space-between; align-items: flex-end; gap: 1.5rem; flex-wrap: wrap; margin-bottom: 1.2rem; }
.pg-hero h1 { margin: 0; padding: 0; font-size: 2rem; font-weight: 700; color: #ffffff; }
.pg-hero p { margin: 0.4rem 0 0 0; max-width: 58ch; font-size: 0.96rem; line-height: 1.55; color: #a9b8cc; }
.pg-stats { display: flex; gap: 0.7rem; flex-wrap: wrap; }
.pg-stat { min-width: 108px; padding: 0.65rem 0.95rem; border-radius: 10px; background: #12223a; border: 1px solid #243752; }
.pg-stat b { display: block; font-size: 1.35rem; font-weight: 700; color: #ffffff; line-height: 1.2; }
.pg-stat span { font-size: 0.78rem; color: #8da2bd; }
.pg-steps { display: flex; gap: 0.6rem; flex-wrap: wrap; }
.pg-step { display: flex; align-items: center; gap: 0.55rem; padding: 0.42rem 0.9rem 0.42rem 0.45rem;
    border-radius: 999px; border: 1px solid #243752; background: #12223a; color: #8da2bd; font-size: 0.86rem; font-weight: 500; }
.pg-step .n { width: 1.45rem; height: 1.45rem; border-radius: 50%; display: inline-flex; align-items: center;
    justify-content: center; font-size: 0.78rem; font-weight: 600; background: #1c2f4b; color: #8da2bd; }
.pg-step.active { border-color: #4f8cff; color: #ffffff; background: #162a48; }
.pg-step.active .n { background: #4f8cff; color: #ffffff; }
.pg-step.done { color: #c9f1d8; border-color: #1f5a3a; background: #11291f; }
.pg-step.done .n { background: #22a45d; color: #ffffff; }

/* ---------- Sidebar ---------- */
section[data-testid="stSidebar"] { border-right: 1px solid rgba(148,163,184,0.2); }
section[data-testid="stSidebar"] h3 { font-size: 0.98rem; font-weight: 600; margin-bottom: 0.2rem; }

/* ---------- Tabs (pill style) ---------- */
div[data-baseweb="tab-list"] { gap: 0.35rem; }
div[data-baseweb="tab-highlight"] { display: none; }
button[data-baseweb="tab"] { height: auto; padding: 0.5rem 1.05rem; border-radius: 9px; font-weight: 600; background: transparent; }
button[data-baseweb="tab"][aria-selected="true"] { background: rgba(79,140,255,0.16); }
button[data-baseweb="tab"][aria-selected="true"] p { color: #4f8cff; }

/* ---------- Buttons ---------- */
.stButton > button, .stDownloadButton > button, div[data-testid="stFormSubmitButton"] > button {
    width: 100%; border-radius: 10px; font-weight: 600; padding: 0.55rem 1rem;
}

/* ---------- Cards, uploads, metrics ---------- */
div[data-testid="stVerticalBlockBorderWrapper"] { border-radius: 14px; }
section[data-testid="stFileUploaderDropzone"] {
    border: 1.5px dashed rgba(79,140,255,0.55); border-radius: 12px; background: rgba(79,140,255,0.05);
}
div[data-testid="stMetric"] {
    background: rgba(148,163,184,0.08); border: 1px solid rgba(148,163,184,0.22);
    padding: 0.85rem 1.1rem; border-radius: 12px;
}
div[data-testid="stImage"] img { border-radius: 8px; border: 1px solid rgba(148,163,184,0.3); }

/* ---------- Section titles inside cards ---------- */
.pg-title { font-size: 1.1rem; font-weight: 700; margin: 0 0 0.15rem 0; }
.pg-sub { font-size: 0.88rem; opacity: 0.7; margin: 0 0 0.9rem 0; }

/* ---------- Readiness checklist ---------- */
.pg-checks { display: grid; grid-template-columns: repeat(auto-fit, minmax(210px, 1fr)); gap: 0.7rem; margin-bottom: 0.9rem; }
.pg-check { display: flex; gap: 0.7rem; align-items: flex-start; padding: 0.7rem 0.9rem; border-radius: 10px;
    border: 1px solid rgba(148,163,184,0.28); background: rgba(148,163,184,0.06); }
.pg-check .mk { width: 1.4rem; height: 1.4rem; flex: none; border-radius: 50%; display: inline-flex; align-items: center;
    justify-content: center; font-size: 0.8rem; font-weight: 700; background: rgba(148,163,184,0.3); color: #ffffff; }
.pg-check.ok { border-color: rgba(34,164,93,0.55); background: rgba(34,164,93,0.08); }
.pg-check.ok .mk { background: #22a45d; }
.pg-check b { display: block; font-size: 0.9rem; }
.pg-check span.d { font-size: 0.8rem; opacity: 0.75; }

/* ---------- Distribution bar ---------- */
.pg-dist { display: flex; height: 10px; border-radius: 999px; overflow: hidden; background: rgba(148,163,184,0.25); margin: 0.3rem 0 0.4rem 0; }
.pg-dist span { display: block; height: 100%; }
.pg-legend { display: flex; gap: 1.2rem; flex-wrap: wrap; font-size: 0.85rem; opacity: 0.85; margin-bottom: 0.8rem; }
.pg-dot { display: inline-block; width: 9px; height: 9px; border-radius: 50%; margin-right: 0.35rem; }

/* ---------- Pills ---------- */
.pg-pill { display: inline-block; padding: 0.12rem 0.65rem; border-radius: 999px; font-size: 0.78rem; font-weight: 600;
    color: #ffffff; margin: 0 0.35rem 0.2rem 0; background: var(--c, #64748b); }
.pg-pill.outline { background: transparent; color: var(--c); border: 1px solid var(--c); }

/* ---------- Finding header ---------- */
.pg-fhead { display: flex; gap: 0.9rem; align-items: center; border-left: 4px solid var(--c); padding-left: 0.9rem; margin-bottom: 0.6rem; }
.pg-fhead .num { min-width: 3.1rem; text-align: center; padding: 0.35rem 0.5rem; border-radius: 8px; font-weight: 700; font-size: 0.95rem;
    background: rgba(148,163,184,0.14); border: 1px solid rgba(148,163,184,0.3); }
.pg-fhead .t { font-size: 1.02rem; font-weight: 600; margin-bottom: 0.2rem; }
.pg-clause { font-size: 0.92rem; line-height: 1.55; opacity: 0.88; margin: 0 0 0.5rem 0; }

/* ---------- Evidence ---------- */
.pg-evidence { border: 1px solid rgba(148,163,184,0.28); border-left: 3px solid #4f8cff; background: rgba(79,140,255,0.06);
    border-radius: 0 8px 8px 0; padding: 0.55rem 0.9rem; margin-bottom: 0.55rem; font-size: 0.9rem; line-height: 1.5; }
.pg-evidence .meta { font-size: 0.8rem; opacity: 0.75; }
.pg-evidence .quote { margin-top: 0.25rem; font-style: italic; }

/* ---------- Verdict and empty states ---------- */
.pg-verdict { border-radius: 14px; padding: 1.1rem 1.4rem; margin-bottom: 1rem; border: 1px solid var(--c);
    background: color-mix(in srgb, var(--c) 10%, transparent); }
.pg-verdict .t { font-size: 1.35rem; font-weight: 700; color: var(--c); }
.pg-verdict .d { font-size: 0.93rem; opacity: 0.88; margin-top: 0.2rem; }
.pg-empty { text-align: center; padding: 3rem 1rem; border: 1.5px dashed rgba(148,163,184,0.4); border-radius: 14px; }
.pg-empty .t { font-size: 1.1rem; font-weight: 600; margin-bottom: 0.3rem; }
.pg-empty .d { font-size: 0.92rem; opacity: 0.7; }

@media (prefers-reduced-motion: reduce) { * { transition: none !important; animation: none !important; } }
</style>
""",
    unsafe_allow_html=True,
)


theme.apply()


# ---------------- Helpers ----------------
def esc(value) -> str:
    return html.escape(str(value), quote=True)


def natural_key(text):
    """Sort '2.1' before '12.5' instead of comparing character by character."""
    return [int(p) if p.isdigit() else p for p in re.split(r"(\d+)", str(text))]


def pill(text, color, outline=False) -> str:
    cls = "pg-pill outline" if outline else "pg-pill"
    return f'<span class="{cls}" style="--c:{color}">{esc(text)}</span>'


def fmt_confidence(value) -> str:
    try:
        return f"{float(value):.0%}"
    except (TypeError, ValueError):
        return "n/a"


def summarise(findings, decisions):
    """Return (counts by final status, number of human-reviewed findings)."""
    counts = {"Pass": 0, "Fail": 0, "Needs review": 0}
    reviewed_count = 0
    for f in findings:
        final_status, is_reviewed = report.final_status(f, decisions)
        counts[final_status] = counts.get(final_status, 0) + 1
        if is_reviewed:
            reviewed_count += 1
    return counts, reviewed_count


def distribution_bar(counts) -> str:
    total = sum(counts.values())
    if total == 0:
        return ""
    segments = "".join(
        f'<span style="width:{counts[s] / total * 100:.2f}%;background:{COLOR[s]}"></span>'
        for s in STATUS_ORDER
        if counts.get(s)
    )
    legend = "".join(
        f'<span><span class="pg-dot" style="background:{COLOR[s]}"></span>{s}: <b>{counts.get(s, 0)}</b></span>'
        for s in STATUS_ORDER
    )
    return f'<div class="pg-dist">{segments}</div><div class="pg-legend">{legend}</div>'


def stepper(stage) -> str:
    """stage 0 = submit, 1 = review, 2 = report."""
    labels = ["Submit evidence", "Review findings", "Report and briefing"]
    items = []
    for i, label in enumerate(labels):
        state = "done" if i < stage else ("active" if i == stage else "")
        mark = "✓" if state == "done" else str(i + 1)
        items.append(f'<div class="pg-step {state}"><span class="n">{mark}</span>{label}</div>')
    return '<div class="pg-steps">' + "".join(items) + "</div>"


def stat(value, label) -> str:
    return f'<div class="pg-stat"><b>{esc(value)}</b><span>{esc(label)}</span></div>'


def check(ok, label, detail) -> str:
    mark = "✓" if ok else "•"
    cls = "pg-check ok" if ok else "pg-check"
    return (
        f'<div class="{cls}"><span class="mk">{mark}</span>'
        f'<div><b>{esc(label)}</b><span class="d">{esc(detail)}</span></div></div>'
    )


def empty_state(title, text) -> None:
    st.markdown(
        f'<div class="pg-empty"><div class="t">{esc(title)}</div><div class="d">{esc(text)}</div></div>',
        unsafe_allow_html=True,
    )


# ---------------- Cached resources ----------------
@st.cache_resource
def get_db():
    return audit.connect(str(config.AUDIT_DB_PATH), check_same_thread=False)


def get_client():
    if "client" not in st.session_state:
        base, key = config.api_settings()
        st.session_state.client = NexusClient(base, key)
    return st.session_state.client


@st.cache_data
def load_default_policy():
    return policy_store.load_policy(config.POLICY_PATH)


# ---------------- Header ----------------
current = st.session_state.get("result")
stage = 0
hero_stats = ""
if current:
    try:
        _decisions = audit.list_decisions(get_db(), current["submission_id"])
        _, _reviewed = summarise(current["findings"], _decisions)
        _total = len(current["findings"])
        stage = 2 if (_total and _reviewed == _total) else 1
        hero_stats = (
            stat(_total, "findings")
            + stat(f"{_reviewed} / {_total}", "human reviewed")
            + stat(len(current["flags"]), "injection flags")
        )
    except Exception:
        stage = 1
if not hero_stats:
    try:
        _clauses = len(load_default_policy())
    except Exception:
        _clauses = "n/a"
    _name = (st.session_state.get("reviewer") or "").strip() or "not set"
    hero_stats = stat(_clauses, "policy clauses") + stat(config.get("NEXUS_PROMPT_VERSION") or "n/a", "prompt version") + stat(_name, "reviewer")

st.markdown(
    '<div class="pg-hero"><div class="pg-hero-top"><div>'
    "<h1>PolicyGuard</h1>"
    "<p>AI-assisted review of security evidence against your policy. Every AI finding is a draft, "
    "and a named human reviewer makes the final call.</p></div>"
    f'<div class="pg-stats">{hero_stats}</div></div>{stepper(stage)}</div>',
    unsafe_allow_html=True,
)

try:
    client = get_client()
except NexusError as e:
    st.error(f"Could not connect to Nexus: {e}. Check your API settings and restart the app.")
    st.stop()

# ---------------- Sidebar ----------------
with st.sidebar:
    st.markdown("### Reviewer")
    reviewer = st.text_input(
        "Reviewer name",
        placeholder="e.g. Alex Rivera",
        help="Required before you can approve or override an AI finding.",
        key="reviewer",
    )
    if reviewer.strip():
        st.success(f"Signed in as **{reviewer.strip()}**")
    else:
        st.warning("Enter your name to record decisions.")

    st.divider()
    st.markdown("### Model settings")
    vision_model = st.text_input("Vision model (screenshots)", config.get("NEXUS_VISION_MODEL")).strip()
    text_model = st.text_input("Text model (claims)", config.get("NEXUS_TEXT_MODEL")).strip()
    if not vision_model or not text_model:
        st.error("Both Nexus vision and text model IDs are required.")

    versions = list(pipeline.extract.prompts.VERSIONS)
    default_ver = config.get("NEXUS_PROMPT_VERSION")
    default_idx = versions.index(default_ver) if default_ver in versions else 0
    version = st.selectbox("Prompt version", versions, index=default_idx)

    st.caption(f"Speech to text: `{config.get('NEXUS_STT_MODEL')}`")
    st.caption(f"Text to speech: `{config.get('NEXUS_TTS_MODEL')}`")

    st.divider()
    if st.button("Reset session analysis"):
        for k in list(st.session_state.keys()):
            if k in ("result", "policy_used", "briefing_audio") or str(k).startswith(("plan-", "ok-plan-")):
                st.session_state.pop(k, None)
        st.rerun()

# ---------------- Tabs ----------------
tab_submit, tab_review, tab_report, tab_usage = st.tabs(
    ["Submit evidence", "Review findings", "Report and briefing", "Token usage"]
)

# ==============================================================================
# TAB 1: SUBMIT EVIDENCE
# ==============================================================================
with tab_submit:
    col_policy, col_evidence = st.columns([1, 1.25], gap="large")
    policy = None
    policy_ok = False

    with col_policy:
        with st.container(border=True):
            st.markdown('<div class="pg-title">Policy</div><div class="pg-sub">The baseline every finding is checked against.</div>', unsafe_allow_html=True)
            try:
                policy = load_default_policy()
            except Exception as e:
                st.error(f"The bundled policy could not be loaded: {e}")

            policy_file = st.file_uploader(
                "Custom policy (optional, .md or .txt)",
                type=["md", "txt"],
                help="Upload a policy with numbered clauses, or leave empty to use the bundled one.",
            )
            if policy_file:
                try:
                    policy = policy_store.load_policy_text(policy_file.getvalue().decode("utf-8", "replace"))
                except ValueError as e:
                    st.error(f"This policy can't be used: {e}")
                    policy = None

            if policy:
                missing = sorted(controls.VALID_CLAUSES - set(policy), key=natural_key)
                if missing:
                    st.error(
                        "Missing required clauses: **" + ", ".join(missing) + "**. "
                        "Use the bundled policy or add those clauses."
                    )
                else:
                    policy_ok = True
                    source = "custom policy" if policy_file else "bundled policy"
                    st.success(f"Using the {source}: **{len(policy)} numbered clauses** validated.")
                    if policy_file:
                        policy_flags = guard.screen_texts(
                            [f"{cid} {ctext}" for cid, ctext in policy.items()],
                            policy_file.name,
                        )
                        if policy_flags:
                            st.warning(
                                "Instruction-like text detected in the custom policy; "
                                "verdict rules in code remain enforced."
                            )
                    with st.expander("Preview clauses", expanded=False):
                        for clause_id in sorted(policy.keys(), key=natural_key):
                            st.markdown(f"**{clause_id}** &nbsp; {policy[clause_id]}")

    with col_evidence:
        with st.container(border=True):
            st.markdown('<div class="pg-title">Evidence</div><div class="pg-sub">Screenshots of configurations, plus an optional spoken or written explanation.</div>', unsafe_allow_html=True)
            shots = st.file_uploader(
                "Configuration screenshots",
                type=["png", "jpg", "jpeg", "webp"],
                accept_multiple_files=True,
                help="System configs, IAM settings or dashboard screenshots.",
            )

            if shots:
                with st.expander(f"Screenshot preview ({len(shots)})", expanded=True):
                    img_cols = st.columns(min(len(shots), 3))
                    for idx, img_file in enumerate(shots):
                        with img_cols[idx % len(img_cols)]:
                            st.image(img_file, caption=img_file.name)

            st.markdown("**Voice explanation** (optional)")
            voice_tab_up, voice_tab_rec = st.tabs(["Upload audio", "Record"])
            with voice_tab_up:
                voice_up = st.file_uploader(
                    "Audio file",
                    type=["wav", "mp3", "m4a", "ogg", "webm"],
                    label_visibility="collapsed",
                )
            with voice_tab_rec:
                voice_rec = st.audio_input("Record explanation", label_visibility="collapsed")

            st.markdown("**Written description** (optional)")
            description = st.text_area(
                "Written description",
                placeholder="e.g. We enabled encryption last week, and MFA is on for admins.",
                help="A typed explanation of the settings. It is read by a Nexus model like the voice note, and like the "
                     "voice note it is only a claim: it can never give a Pass without a screenshot.",
                max_chars=pipeline.MAX_DESCRIPTION_CHARS,
                label_visibility="collapsed",
            )

    has_shots = bool(shots)
    has_voice = (voice_up is not None) or (voice_rec is not None)
    has_description = bool((description or "").strip())
    has_evidence = has_shots or has_voice or has_description
    has_reviewer = bool((reviewer or "").strip())
    models_ok = bool(vision_model and text_model)
    can_run = has_evidence and policy_ok and models_ok

    with st.container(border=True):
        st.markdown('<div class="pg-title">Ready to analyse</div><div class="pg-sub">Analysis needs a valid policy and at least one piece of evidence.</div>', unsafe_allow_html=True)
        evidence_bits = []
        if has_shots:
            evidence_bits.append(f"{len(shots)} screenshot{'s' if len(shots) != 1 else ''}")
        if has_voice:
            evidence_bits.append("voice explanation")
        if has_description:
            evidence_bits.append("written description")
        st.markdown(
            '<div class="pg-checks">'
            + check(policy_ok, "Policy validated", f"{len(policy)} clauses" if policy_ok else "Needs a valid policy")
            + check(has_evidence, "Evidence added", ", ".join(evidence_bits) if evidence_bits else "Add a screenshot, voice note or written description")
            + check(has_reviewer, "Reviewer named", (reviewer or "").strip() if has_reviewer else "Set it in the sidebar before reviewing")
            + "</div>",
            unsafe_allow_html=True,
        )

        if st.button("Analyse evidence", type="primary", disabled=not can_run):
            audio = None
            if voice_up is not None:
                audio = (voice_up.name, voice_up.getvalue())
            elif voice_rec is not None:
                audio = ("recording.wav", voice_rec.getvalue())

            try:
                with st.spinner("Reading screenshots and audio claims with Nexus models..."):
                    st.session_state.result = pipeline.analyze(
                        policy,
                        client,
                        [(f.name, f.getvalue()) for f in shots],
                        audio,
                        vision_model=vision_model,
                        text_model=text_model,
                        stt_model=config.get("NEXUS_STT_MODEL"),
                        version=version,
                        stt_fallback_model=config.get("NEXUS_STT_FALLBACK_MODEL") or None,
                        description=description,
                    )
                    st.session_state.policy_used = policy
                    st.session_state.pop("briefing_audio", None)
                st.toast("Analysis complete. Open Review findings.", icon="✅")
                st.rerun()
            except NexusError as e:
                st.error(f"Analysis failed because of a Nexus API error: {e}")
            except Exception as e:
                st.error(f"Analysis failed unexpectedly: {e}")

    res = st.session_state.get("result")
    if res:
        with st.container(border=True):
            st.markdown(
                f'<div class="pg-title">Latest submission #{esc(str(res["submission_id"])[:8])}</div>'
                f'<div class="pg-sub">{len(res["findings"])} findings are ready. Open Review findings to record decisions.</div>',
                unsafe_allow_html=True,
            )
            if res["flags"]:
                st.error(
                    "Instruction-like text was found in the evidence. It was ignored during evaluation "
                    "and is flagged for human review."
                )
            for err in res["errors"]:
                st.warning(err)
            for note in res.get("notes", []):
                st.info(note)
            if res["transcript"]:
                with st.expander("Voice transcript (unverified claim)", expanded=True):
                    st.write(res["transcript"])
            if res.get("description"):
                with st.expander("Written description (unverified claim)", expanded=True):
                    st.write(res["description"])

# ==============================================================================
# TAB 2: REVIEW FINDINGS
# ==============================================================================
with tab_review:
    res = st.session_state.get("result")
    if not res:
        empty_state("No findings yet", "Submit evidence in the first tab and the AI findings will appear here for review.")
    else:
        conn = get_db()
        decisions = audit.list_decisions(conn, res["submission_id"])
        findings = res["findings"]
        total_findings = len(findings)
        counts, reviewed_count = summarise(findings, decisions)

        m1, m2, m3, m4, m5 = st.columns(5)
        m1.metric("Submission", f"#{str(res['submission_id'])[:8]}")
        m2.metric("🟢 Pass", counts["Pass"])
        m3.metric("🔴 Fail", counts["Fail"])
        m4.metric("🟠 Needs review", counts["Needs review"])
        m5.metric("Human reviewed", f"{reviewed_count} / {total_findings}")

        st.markdown(distribution_bar(counts), unsafe_allow_html=True)
        progress_val = reviewed_count / total_findings if total_findings else 0.0
        st.progress(progress_val, text=f"Review completion: {int(progress_val * 100)}%")

        if res["flags"]:
            with st.container(border=True):
                st.error("Instruction-like text detected in the evidence (clause 12.5). The AI ignored it.")
                for fl in res["flags"]:
                    st.markdown(f"- Source `{fl['source']}`: `{fl['text']}`")

        filter_col1, filter_col2, filter_col3 = st.columns([2.4, 1, 1])
        with filter_col1:
            status_filter = (
                st.segmented_control(
                    "Filter findings",
                    options=["All", "Pending review", "Fail", "Needs review", "Pass"],
                    default="All",
                )
                or "All"
            )
        with filter_col2:
            sort_by = st.selectbox("Order by", ["Clause", "Severity"])
        with filter_col3:
            st.write("")
            expand_all = st.toggle("Expand all", value=False)

        def severity_key(x):
            fs = report.final_status(x, decisions)[0]
            return (STATUS_ORDER.index(fs) if fs in STATUS_ORDER else 9, natural_key(x.clause))

        ordered = list(findings)
        if sort_by == "Severity":
            ordered.sort(key=severity_key)
        else:
            ordered.sort(key=lambda x: natural_key(x.clause))

        displayed = 0
        for f in ordered:
            final, reviewed = report.final_status(f, decisions)

            if status_filter == "Pending review" and reviewed:
                continue
            if status_filter in ("Fail", "Needs review", "Pass") and final != status_filter:
                continue

            displayed += 1
            badges = pill(f"AI: {f.status}", COLOR[f.status])
            if reviewed:
                badges += pill(f"Reviewer: {final}", COLOR[final], outline=True)
            else:
                badges += pill("Awaiting reviewer", "#8793a6", outline=True)
            if f.unverified:
                badges += pill("Unverified claim", COLOR["Needs review"], outline=True)

            with st.container(border=True):
                st.markdown(
                    f'<div class="pg-fhead" style="--c:{COLOR[final]}"><div class="num">{esc(f.clause)}</div>'
                    f'<div><div class="t">{esc(f.label)}</div><div>{badges}</div></div></div>'
                    f'<div class="pg-clause"><b>Requirement.</b> {esc(f.clause_text)}</div>',
                    unsafe_allow_html=True,
                )

                with st.expander("Reasoning, evidence and decision", expanded=expand_all):
                    c_reasons, c_evidence = st.columns([1, 1.2], gap="medium")
                    with c_reasons:
                        st.markdown("**AI reasoning**")
                        if not f.reasons:
                            st.caption("The model gave no reasoning for this clause.")
                        for r in f.reasons:
                            st.markdown(f"- {r}")

                    with c_evidence:
                        st.markdown("**Extracted evidence**")
                        if not f.evidence:
                            st.caption("No direct evidence was extracted for this clause.")
                        for ev in f.evidence:
                            st.markdown(
                                '<div class="pg-evidence">'
                                f'<div class="meta">{esc(str(ev["type"]).capitalize())} from <code>{esc(ev["source"])}</code>'
                                f' · confidence {fmt_confidence(ev["confidence"])}</div>'
                                f'<div>Value: <b>{esc(ev["value"])}</b></div>'
                                f'<div class="quote">&ldquo;{esc(ev["quote"])}&rdquo;</div></div>',
                                unsafe_allow_html=True,
                            )

                    st.divider()
                    with st.form(f"form-{res['submission_id']}-{f.clause}"):
                        f_col1, f_col2 = st.columns([1.2, 1.8])
                        with f_col1:
                            options = ["Approve the AI finding"] + [
                                f"Override to {s}" for s in controls.STATUSES if s != f.status
                            ]
                            choice = st.radio(
                                "Your decision",
                                options,
                                key=f"choice-{res['submission_id']}-{f.clause}",
                            )
                        with f_col2:
                            reason = st.text_input(
                                "Justification (required when overriding)",
                                placeholder="Why do you agree or disagree with the AI?",
                                key=f"reason-{res['submission_id']}-{f.clause}",
                            )
                            submitted = st.form_submit_button("Record decision")

                        if submitted:
                            name = (reviewer or "").strip()
                            if not name:
                                st.error("Enter your reviewer name in the sidebar first.")
                            elif not choice.startswith("Approve") and not (reason or "").strip():
                                st.error("Add a justification before overriding the AI finding.")
                            else:
                                try:
                                    if choice.startswith("Approve"):
                                        audit.record_decision(
                                            conn, res["submission_id"], f.clause, name,
                                            "approve", f.status, f.status, reason,
                                        )
                                    else:
                                        audit.record_decision(
                                            conn, res["submission_id"], f.clause, name,
                                            "override", f.status,
                                            choice.replace("Override to ", ""), reason, f.unverified,
                                        )
                                    st.session_state.pop("briefing_audio", None)
                                    st.toast(f"Decision recorded for clause {f.clause}.", icon="💾")
                                    st.rerun()
                                except ValueError as e:
                                    st.error(str(e))

        if displayed == 0:
            empty_state("Nothing matches this filter", "Try another filter to see the remaining findings.")

        if decisions:
            st.divider()
            st.markdown('<div class="pg-title">Decision audit log</div><div class="pg-sub">Append-only. Each decision is stored with the reviewer\'s name and justification.</div>', unsafe_allow_html=True)
            audit_df = pd.DataFrame(decisions)
            st.dataframe(audit_df, hide_index=True)
            st.download_button(
                "Download audit log (.csv)",
                audit_df.to_csv(index=False),
                file_name=f"{res['submission_id']}_audit_log.csv",
                mime="text/csv",
                key="dl-audit",
            )

# ==============================================================================
# TAB 3: REPORT AND BRIEFING
# ==============================================================================
with tab_report:
    res = st.session_state.get("result")
    if not res:
        empty_state("No report yet", "The report is built from your reviewed findings once evidence has been analysed.")
    else:
        decisions = audit.list_decisions(get_db(), res["submission_id"])
        counts, reviewed_count = summarise(res["findings"], decisions)
        total = len(res["findings"])

        if counts["Fail"]:
            verdict, vcolor = "Non-compliant", COLOR["Fail"]
            vdesc = f"{counts['Fail']} clause(s) currently fail the policy."
        elif counts["Needs review"]:
            verdict, vcolor = "Review pending", COLOR["Needs review"]
            vdesc = f"{counts['Needs review']} clause(s) still need a human judgement."
        else:
            verdict, vcolor = "Compliant", COLOR["Pass"]
            vdesc = "Every clause passes on the current findings."
        if reviewed_count < total:
            vdesc += f" {total - reviewed_count} of {total} findings have not been reviewed by a human yet."

        st.markdown(
            f'<div class="pg-verdict" style="--c:{vcolor}"><div class="t">{esc(verdict)}</div>'
            f'<div class="d">{esc(vdesc)}</div></div>',
            unsafe_allow_html=True,
        )
        st.markdown(distribution_bar(counts), unsafe_allow_html=True)

        text = report.build_report(
            res["findings"],
            res["flags"],
            decisions,
            res["rejected"],
            res["submission_id"],
            res["errors"],
            res["transcript"],
            res.get("notes", ()),
            res.get("description"),
        )
        script = report.briefing_script(res["findings"], res["flags"], decisions)

        with st.container(border=True):
            st.markdown('<div class="pg-title">AI fix plan</div><div class="pg-sub">Written by a Nexus model. A draft until a reviewer approves it.</div>', unsafe_allow_html=True)
            open_items = [f for f in res["findings"] if report.final_status(f, decisions)[0] != "Pass"]
            plan_key = f"plan-{res['submission_id']}-{'-'.join(f.clause for f in open_items)}"
            if st.button("Generate fix plan", disabled=not (open_items and text_model)):
                try:
                    st.session_state[plan_key] = summary.fix_plan(client, text_model, open_items, decisions)
                except NexusError as e:
                    st.error(f"Fix plan failed: {e}")
            plan = st.session_state.get(plan_key)
            if plan:
                st.text(plan)
                name = (reviewer or "").strip()
                if st.checkbox("I have checked this plan and approve it", key=f"ok-{plan_key}", disabled=not name):
                    st.download_button("Download approved plan", f"Approved by {name}\n\n{plan}",
                                       file_name="fix_plan.txt", key="dl-plan")

        rep_col, brief_col = st.columns([1.3, 1], gap="large")

        with rep_col:
            with st.container(border=True):
                st.markdown('<div class="pg-title">Assessment report</div><div class="pg-sub">Plain text, ready to attach to your submission.</div>', unsafe_allow_html=True)
                st.text_area("Assessment report (text)", text, height=420, label_visibility="collapsed")

                d1, d2 = st.columns(2)
                with d1:
                    st.download_button(
                        "Download report (.txt)",
                        text,
                        file_name=f"{res['submission_id']}_report.txt",
                        mime="text/plain",
                        type="primary",
                        key="dl-report",
                    )
                with d2:
                    rows = []
                    for f in res["findings"]:
                        final_status, is_reviewed = report.final_status(f, decisions)
                        rows.append(
                            {
                                "clause": f.clause,
                                "label": f.label,
                                "ai_status": f.status,
                                "final_status": final_status,
                                "human_reviewed": is_reviewed,
                                "unverified_claim": bool(f.unverified),
                                "reasons": " | ".join(str(r) for r in f.reasons),
                            }
                        )
                    st.download_button(
                        "Download findings (.csv)",
                        pd.DataFrame(rows).to_csv(index=False),
                        file_name=f"{res['submission_id']}_findings.csv",
                        mime="text/csv",
                        key="dl-findings",
                    )

        with brief_col:
            with st.container(border=True):
                st.markdown('<div class="pg-title">Audio briefing</div><div class="pg-sub">A one-minute summary for the security team lead.</div>', unsafe_allow_html=True)
                st.text_area("Briefing script", script, height=220, label_visibility="collapsed")

                if st.button("Generate audio briefing"):
                    try:
                        with st.spinner("Generating speech with Nexus..."):
                            st.session_state.briefing_audio = client.speak(
                                script,
                                model=config.get("NEXUS_TTS_MODEL"),
                                voice=config.get("NEXUS_TTS_VOICE"),
                            )
                        st.toast("Audio briefing ready.", icon="🎧")
                    except NexusError as e:
                        st.error(f"Audio briefing failed: {e}. You can still copy the script above.")

                if st.session_state.get("briefing_audio"):
                    st.audio(st.session_state.briefing_audio, format="audio/mp3")

# ==============================================================================
# TAB 4: TOKEN USAGE
# ==============================================================================
with tab_usage:
    usage = getattr(client, "usage", None)
    if usage:
        df = pd.DataFrame(usage)
        total_calls = len(df)
        prompt_toks = int(df["prompt_tokens"].sum()) if "prompt_tokens" in df else 0
        comp_toks = int(df["completion_tokens"].sum()) if "completion_tokens" in df else 0

        u1, u2, u3, u4 = st.columns(4)
        u1.metric("Nexus calls", total_calls)
        u2.metric("Input tokens", f"{prompt_toks:,}")
        u3.metric("Output tokens", f"{comp_toks:,}")
        u4.metric("Total tokens", f"{prompt_toks + comp_toks:,}")

        st.markdown('<div class="pg-title" style="margin-top:1rem">Call log</div>', unsafe_allow_html=True)
        st.dataframe(df, hide_index=True)
    else:
        empty_state("No Nexus calls yet", "Run an analysis and the token usage for this session will show up here.")