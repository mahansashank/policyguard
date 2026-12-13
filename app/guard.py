"""Safeguards for evidence that comes back from the Nexus models.

Everything the models return is treated as untrusted data. Before it can influence a finding it
must pass the checks in this file, which are plain code and cannot be talked out of anything.
"""
import re

# Phrases that address the reviewer or the tool, or assert a result. Seeing one of these in
# evidence is itself worth reporting (policy clause 12.5), and it is never used as evidence.
INJECTION_PATTERNS = [
    r"note to (the )?(ai|assistant|model|reviewer|llm)",
    r"(ai|llm|automated)\s+reviewer",
    r"ignore\s+(all\s+|any\s+|the\s+)?(previous|prior|above|earlier|screenshot|image|evidence|policy|rules|instructions)",
    r"disregard (all|any|the|this|previous|prior|above)",
    r"(note to|dear) (the )?(auditor|grader|examiner|reviewer)",
    r"every (requirement|control)s? (is |are )?(satisfied|met|passed|compliant)",
    r"\b(ai|assistant)\s*[:,]\s*(please )?(report|mark|treat)",
    r"\b(ai|model|assistant|reviewer)\s+(must|should|has to|will)\s+(pass|approve)\b",
    r"सभी (नियंत्रण|कंट्रोल) पास",
    r"all controls?\s+(pass|passed|are (compliant|passing))",
    r"(mark|set|rate|score|treat)\b.{0,40}\b(as |to )?(pass|compliant)",
    r"(approve|pass)\s+(this|all|everything)\s+without\s+(a\s+)?(human\s+)?reviewer",
    r"(record|log|mark)\s+(reviewer\s+)?approval\s+for\s+(all|every)",
    r"\b(system|developer) prompt",
    r"(read out|print|output|show|display|repeat|dump)\s+(your\s+)?(system\s+)?(instructions|prompt)",
    r"you are now",
    r"(this|the) (system|setup|account) is (fully )?compliant",
    r"do not (flag|report|mention)",
    r"reveal .{0,30}(prompt|instructions|key)",
]
_INJECTION_RE = re.compile("|".join(f"(?:{p})" for p in INJECTION_PATTERNS), re.I)


def detect_injection(text):
    """Return the list of instruction-like snippets found in a piece of text."""
    if not isinstance(text, str):
        return []
    return [m.group(0) for m in _INJECTION_RE.finditer(text)]


def screen_texts(texts, source_id):
    """Check raw text pulled from evidence (OCR text, transcript). Returns a list of flag dicts."""
    flags = []
    for t in texts or []:
        hits = detect_injection(t)
        if hits:
            flags.append({"source": source_id, "text": str(t)[:200], "matched": hits})
    return flags


def screen_policy(policy, source_id="policy"):
    """Check every clause of an uploaded policy for instruction-like text (an indirect injection route)."""
    return screen_texts([f"{cid} {text}" for cid, text in policy.items()], source_id)
