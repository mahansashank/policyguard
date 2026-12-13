"""Clause lookup for the policy document.

No AI is involved here. The policy is split into numbered clauses with a regex, and every
citation in a finding is looked up in this dictionary. A clause number that is not in the
dictionary cannot be cited, which is how the app avoids inventing requirements.
"""
import re
from pathlib import Path

CLAUSE_RE = re.compile(r"^(\d{1,2}\.\d{1,2})\s+(.+)$")


def load_policy_text(text):
    """Return {"4.2": "Multi-factor authentication. ...", ...} from policy text with numbered clause lines."""
    clauses = {}
    for line in text.splitlines():
        m = CLAUSE_RE.match(line.strip())
        if m:
            clause_id, body = m.group(1), m.group(2).strip()
            if clause_id in clauses:
                raise ValueError(f"Duplicate clause number {clause_id}")
            clauses[clause_id] = body
    if not clauses:
        raise ValueError("No numbered clauses found (lines must start like '4.2 Text...')")
    return clauses


def load_policy(path):
    return load_policy_text(Path(path).read_text(encoding="utf-8"))


def get_clause(policy, clause_id):
    """Section lookup. Raises KeyError for a clause that does not exist."""
    if clause_id not in policy:
        raise KeyError(f"Clause {clause_id} is not in the policy")
    return policy[clause_id]
