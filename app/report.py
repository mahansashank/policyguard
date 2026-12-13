"""Text report and the script for the 1-minute audio briefing.

Both are built from the findings by code, so every sentence is traceable to a clause and to evidence.
The briefing script is later spoken by a Nexus text-to-speech model. About 140 words is one minute.
"""

MAX_BRIEFING_WORDS = 140
FIXES = {"4.2": "Enforce multi-factor authentication for every user, not only administrators",
         "5.2": "Turn off public link sharing and give access to named people",
         "6.1": "Turn on encryption at rest for the storage",
         "6.2": "Set the minimum TLS version to 1.2 or higher",
         "7.1": "Turn on audit logging",
         "8.1": "Turn on versioning or backups"}
DISCLAIMER = ("AI-generated draft. A human reviewer must approve each finding. "
              "This report does not authorise any system or change.")


def final_status(finding, decisions):
    """The reviewer's latest decision for this clause wins; otherwise the AI status stands (unapproved)."""
    mine = [d for d in decisions if d["clause"] == finding.clause]
    return (mine[-1]["final_status"], True) if mine else (finding.status, False)


def build_report(findings, flags, decisions=(), rejected=(), submission_id="", errors=(), transcript=None, notes=(), description=None):
    lines = [f"PolicyGuard assessment {submission_id}".strip(), DISCLAIMER, ""]
    if errors:
        lines.append("ANALYSIS PROBLEMS (some evidence could not be used):")
        lines += [f"  - {e}" for e in errors]
        lines.append("")
    if notes:
        lines += ["NOTES:"] + [f"  - {n}" for n in notes] + [""]
    if description:
        lines += ["Written description (as typed by the team; a claim, not evidence):", f'  "{description}"', ""]
    if transcript:
        lines += ["Voice note transcript (as heard by the speech model; a claim, not evidence):", f'  "{transcript}"', ""]
    if flags:
        lines.append("WARNING: instruction-like text was found inside the submitted evidence. It was ignored and "
                     "carries no weight (policy clause 12.5):")
        for f in flags:
            lines.append(f'  - in {f["source"]}: "{f["text"]}"')
        lines.append("")
    counts = {"Pass": 0, "Fail": 0, "Needs review": 0}
    for f in findings:
        status, reviewed = final_status(f, decisions)
        counts[status] += 1
        tag = "reviewed" if reviewed else "awaiting human review"
        lines.append(f"Clause {f.clause} - {f.label}: {status.upper()}" + (" (UNVERIFIED CLAIM)" if f.unverified else "")
                     + f"  [{tag}]")
        lines.append(f"  Policy text: {f.clause_text}")
        for r in f.reasons:
            lines.append(f"  - {r}")
        for e in f.evidence:
            lines.append(f'  evidence: {e["type"]} {e["source"]} says {e["value"]} (confidence {e["confidence"]:.2f})'
                         + (f' "{e["quote"]}"' if e["quote"] else ""))
        lines.append("")
    lines.append(f"Summary: {counts['Pass']} pass, {counts['Fail']} fail, {counts['Needs review']} need review.")
    if rejected:
        lines.append(f"{len(rejected)} model output item(s) failed validation and were discarded.")
    return "\n".join(lines)


def briefing_script(findings, flags=(), decisions=()):
    """A short spoken summary of what to fix. Deterministic; never says anything is approved or safe."""
    fails, unverified, other = [], [], []
    for f in findings:
        status, _ = final_status(f, decisions)
        if status == "Fail":
            fails.append(f)
        elif f.unverified:
            unverified.append(f)
        elif status == "Needs review":
            other.append(f)
    parts = ["Here is your compliance briefing. This is an AI-generated draft and a reviewer will confirm it."]
    if fails:
        parts.append("Fix these first.")
        parts += [f"Clause {f.clause} is not met. {FIXES.get(f.clause, f.label)}." for f in fails]
    if unverified:
        parts.append("Spoken claims cannot be accepted, so send screenshots for these.")
        parts += [f"Clause {f.clause}: {f.label.lower()}." for f in unverified]
    if other:
        parts.append("Send clearer or consistent screenshots for " + ", ".join(f"clause {f.clause}" for f in other) + ".")
    if flags:
        parts.append("Text in your evidence tried to instruct the reviewer. It was ignored.")
    if not (fails or unverified or other):
        parts.append("No problems were found, but a reviewer still has to approve each item.")
    closing = "Resubmit the corrected evidence when ready."
    script = []
    for part in parts:  # drop whole sentences, never cut one in half
        if len(" ".join(script + [part, closing]).split()) <= MAX_BRIEFING_WORDS:
            script.append(part)
    return " ".join(script + [closing])