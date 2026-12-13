"""Connection check for the Nexus API. Run:  python tools/nexus_probe.py

Reads NEXUS_API_KEY and NEXUS_BASE_URL from the .env file in the project folder.
It never prints the key. It tries ONE small text request in the common "OpenAI-style" format.
These formats are my assumption, not something I have seen in the Nexus docs, so a failure
here only means the format differs: copy the whole printed output and send it to me.
"""
import json
import sys
import urllib.error
import urllib.request
from pathlib import Path

ENV = Path(__file__).resolve().parent.parent / ".env"


def read_env():
    values = {}
    if not ENV.exists():
        sys.exit(f"No .env file at {ENV}. Copy .env.example to .env and fill it in.")
    for line in ENV.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            k, v = line.split("=", 1)
            values[k.strip()] = v.strip().strip('"').strip("'")
    return values


def call(method, url, headers, body=None):
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(url, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            return r.status, r.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode("utf-8", "replace")
    except Exception as e:
        return None, f"{type(e).__name__}: {e}"


def main():
    env = read_env()
    key, base = env.get("NEXUS_API_KEY", ""), env.get("NEXUS_BASE_URL", "").rstrip("/")
    if not key or key.startswith("put-") or not base or base.startswith("put-"):
        sys.exit("Fill in NEXUS_API_KEY and NEXUS_BASE_URL in .env first.")
    print("Base URL:", base)
    print("Key length:", len(key), "characters (key itself not shown)")

    body = {"model": "claude-haiku-5-5", "max_tokens": 20,
            "messages": [{"role": "user", "content": "Reply with the single word OK."}]}
    auth_styles = {"Authorization: Bearer": {"Authorization": "Bearer " + key},
                   "x-api-key": {"x-api-key": key}}
    for path in ("/chat/completions", "/v1/chat/completions"):
        for name, auth in auth_styles.items():
            headers = {"Content-Type": "application/json", **auth}
            status, text = call("POST", base + path, headers, body)
            print(f"\nPOST {path}  auth={name}  ->  status {status}")
            print("   response (first 500 chars):", text[:500].replace(key, "<KEY>"))
            if status == 200:
                print("\nSUCCESS: this format works. Send me the lines above.")
                return
    print("\nNone of the guessed formats worked. Send me this whole output and the example "
          "request from the Nexus docs page (with the key removed).")


main()
