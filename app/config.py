"""Settings. The API key is read from the environment (.env file) and never written anywhere else."""
import os
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent
load_dotenv(ROOT / ".env")

POLICY_PATH = ROOT / "policy" / "security_policy.md"
AUDIT_DB_PATH = ROOT / "policyguard_audit.db"

# Models are named in one place. They can be changed in .env without touching the code.
DEFAULTS = {
    "NEXUS_BASE_URL": "https://nexusapi.navigatelabs.ai",
    "NEXUS_VISION_MODEL": "claude-haiku-5-5",
    "NEXUS_TEXT_MODEL": "claude-haiku-5-5",
    "NEXUS_STT_MODEL": "whisper-1",
    "NEXUS_STT_FALLBACK_MODEL": "gemini-3.1-flash-lite",
    "NEXUS_TTS_MODEL": "polly-standard",
    "NEXUS_TTS_VOICE": "Joanna",
    "NEXUS_PROMPT_VERSION": "v1",
}


def get(name):
    return os.environ.get(name) or DEFAULTS.get(name, "")


def api_settings():
    return get("NEXUS_BASE_URL"), get("NEXUS_API_KEY")
