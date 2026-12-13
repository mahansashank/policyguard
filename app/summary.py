"""Model-written fix plan. It sees only code-generated findings, never raw evidence text."""
import json

from .nexus import NexusError
from .report import final_status

SYSTEM = ("You write a short fix plan for a team lead. Use only the findings given. Never add a requirement. "
          "Never say a control passes. If unsure, say a reviewer must check. Reply with JSON only: "
          '{"summary": "max 50 words", "actions": [{"clause": "n.n", "action": "max 20 words"}]}')


def fix_plan(client, model, open_findings, decisions=()):
    """open_findings: findings whose final status is not Pass."""
    items = [{"clause": f.clause, "control": f.label, "status": final_status(f, decisions)[0], "why": f.reasons}
             for f in open_findings]
    out = client.chat_json(task="summary", model=model, max_tokens=500, messages=[
        {"role": "system", "content": SYSTEM}, {"role": "user", "content": json.dumps(items)}])
    allowed = {i["clause"] for i in items}
    actions = out.get("actions")
    if not isinstance(out.get("summary"), str) or not isinstance(actions, list):
        raise NexusError("the model returned an invalid fix plan")
    lines = [f"Clause {a['clause']}: {a['action']}" for a in actions
             if isinstance(a, dict) and str(a.get("clause")) in allowed and isinstance(a.get("action"), str)]
    if not lines:
        raise NexusError("the fix plan cited no valid clause")
    return out["summary"] + "\n\n" + "\n".join(lines)