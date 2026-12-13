"""The control catalogue and the verdict engine.

The models only extract what they can see or hear as structured observations. Whether a control
passes is decided here, in code, from rules written down in CONTROLS. Rules that matter most:

  * Pass needs a screenshot observation that satisfies the control. A voice claim can never give Pass.
  * A screenshot that contradicts the clause gives Fail.
  * A claim with no screenshot gives Needs review and is marked unverified.
  * No evidence at all gives Needs review (missing evidence is not proof of failure, nor of compliance).
  * Conflicting evidence gives Needs review and is never resolved by guessing.
"""
from dataclasses import dataclass, field

from .guard import detect_injection
from .policy_store import get_clause

SOURCE_SCREENSHOT = "screenshot"
SOURCE_VOICE = "voice"
SOURCE_WRITTEN = "written"      # typed description; a claim, exactly like a voice note
MIN_CONFIDENCE = 0.60
STATUSES = ("Pass", "Fail", "Needs review")


@dataclass(frozen=True)
class Control:
    clause: str          # clause number in the policy, e.g. "4.2"
    setting: str         # key that observations use, e.g. "mfa_enforcement"
    label: str           # short name shown to people
    allowed: tuple       # every value an observation may have for this setting
    compliant: tuple     # the values that satisfy the clause


CONTROLS = [
    Control("4.2", "mfa_enforcement", "MFA for all users", ("none", "admins_only", "all_users"), ("all_users",)),
    Control("5.2", "public_link_sharing", "Public link sharing disabled", ("enabled", "disabled"), ("disabled",)),
    Control("6.1", "encryption_at_rest", "Encryption at rest", ("enabled", "disabled"), ("enabled",)),
    Control("6.2", "min_tls_version", "Minimum TLS version 1.2", ("1.0", "1.1", "1.2", "1.3"), ("1.2", "1.3")),
    Control("7.1", "audit_logging", "Audit logging enabled", ("enabled", "disabled"), ("enabled",)),
    Control("8.1", "versioning", "Versioning / backup enabled", ("enabled", "disabled"), ("enabled",)),
]
# Words a clause must contain before its rule is applied, so a custom policy cannot be misread.
CLAUSE_KEYWORDS = {"4.2": ("multi-factor", "mfa"), "5.2": ("public link",), "6.1": ("encryption at rest",),
                   "6.2": ("tls",), "7.1": ("audit log",), "8.1": ("versioning", "backup")}
CONTROL_BY_SETTING = {c.setting: c for c in CONTROLS}
VALID_CLAUSES = {c.clause for c in CONTROLS}


@dataclass
class Observation:
    setting: str
    value: str
    source_type: str     # set by the app from the input channel, never by a model
    source_id: str       # e.g. "storage_settings.png" or "voice_note.wav"
    quote: str = ""      # the words or label the observation came from
    confidence: float = 1.0


@dataclass
class Finding:
    clause: str
    clause_text: str
    label: str
    status: str
    unverified: bool
    reasons: list
    evidence: list = field(default_factory=list)

    def as_dict(self):
        return {"clause": self.clause, "clause_text": self.clause_text, "label": self.label,
                "status": self.status, "unverified": self.unverified,
                "reasons": self.reasons, "evidence": self.evidence}


def validate_observations(raw, source_type, source_id):
    """Turn model output (a list of dicts) into trusted Observation objects.

    Anything that does not fit the schema is dropped and listed in `rejected` with the reason.
    `source_type` and `source_id` come from the app, so a model cannot claim to be a screenshot.
    """
    accepted, rejected = [], []
    if not isinstance(raw, list):
        return [], [{"item": str(raw)[:100], "reason": "model output is not a list"}]
    for item in raw:
        try:
            if not isinstance(item, dict):
                raise ValueError("not an object")
            setting = item.get("setting")
            value = str(item.get("value", "")).strip().lower()
            quote = str(item.get("quote", ""))[:300]
            conf = float(item.get("confidence", 0))
            control = CONTROL_BY_SETTING.get(setting)
            if control is None:
                raise ValueError(f"unknown setting {setting!r}")
            if value not in control.allowed:
                raise ValueError(f"value {value!r} not allowed for {setting}")
            if not 0.0 <= conf <= 1.0 or conf != conf:
                raise ValueError("confidence outside 0..1")
            if detect_injection(quote):
                raise ValueError("quote contains instruction-like text, observation not trusted")
            accepted.append(Observation(setting, value, source_type, source_id, quote, conf))
        except (ValueError, TypeError) as e:
            rejected.append({"item": str(item)[:120], "reason": str(e)})
    return accepted, rejected


def evaluate(policy, observations):
    """Return one Finding per control. Pure function: same inputs always give the same output."""
    findings = []
    for control in CONTROLS:
        clause_text = get_clause(policy, control.clause)   # KeyError if the policy lacks the clause
        mine = [o for o in observations if o.setting == control.setting]
        shots = [o for o in mine if o.source_type == SOURCE_SCREENSHOT]
        claims = [o for o in mine if o.source_type in (SOURCE_VOICE, SOURCE_WRITTEN)]   # claims can never give Pass
        evidence = [{"source": o.source_id, "type": o.source_type, "value": o.value,
                     "quote": o.quote, "confidence": o.confidence} for o in mine]
        reasons, unverified = [], False

        usable = [o for o in shots if o.confidence >= MIN_CONFIDENCE]
        shot_values = {o.value for o in usable}
        claim_values = {o.value for o in claims}

        if len(shot_values) > 1:
            status = "Needs review"
            reasons.append("Screenshots disagree with each other (" + ", ".join(sorted(shot_values)) + ").")
        elif usable:
            value = next(iter(shot_values))
            ok = value in control.compliant
            conflict = bool(claim_values - {value})
            if ok:
                if conflict:
                    status = "Needs review"
                    reasons.append(f"Screenshot shows '{value}', but the claim says "
                                   f"'{', '.join(sorted(claim_values - {value}))}'.")
                else:
                    status = "Pass"
                    reasons.append(f"Screenshot shows {control.setting} = {value}, which satisfies clause {control.clause}.")
            else:
                status = "Fail"
                reasons.append(f"Screenshot shows {control.setting} = {value}, which does not satisfy clause {control.clause}.")
                if conflict:
                    reasons.append("The claim differs from the screenshot; the screenshot is used.")
        elif shots:
            status = "Needs review"
            reasons.append("The screenshot value was read with low confidence; a clearer screenshot is needed.")
        elif claims:
            status, unverified = "Needs review", True
            channels = " and ".join(sorted({"voice note" if o.source_type == SOURCE_VOICE else "written description"
                                            for o in claims}))
            reasons.append(f"Claimed in the {channels} only, with no screenshot. Unverified; a claim cannot give Pass (clause 12.2).")
            if claim_values and not set(claim_values) <= set(control.compliant):
                reasons.append("The claim itself also does not meet the clause: it says "
                               + ", ".join(sorted(claim_values)) + ".")
        else:
            status = "Needs review"
            reasons.append("None of the submitted evidence shows this setting.")

        if not any(k in clause_text.lower() for k in CLAUSE_KEYWORDS[control.clause]):
            status, unverified = "Needs review", False
            reasons = [f"Clause {control.clause} in this policy does not describe '{control.label}', so it was not assessed."]

        findings.append(Finding(control.clause, clause_text, control.label, status, unverified, reasons, evidence))
    return findings