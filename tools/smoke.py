"""Check each Nexus capability with your real files.   python tools/smoke.py [screenshot.png] [voice.wav]

Prints what each model returned and the token usage. Writes briefing_test.mp3 if text-to-speech works.
Run from the project folder (the one that contains .env).
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from app import config, pipeline, policy_store  # noqa: E402
from app.nexus import NexusClient, NexusError  # noqa: E402

client = NexusClient(*config.api_settings())
policy = policy_store.load_policy(config.POLICY_PATH)
args = sys.argv[1:]
image = next((a for a in args if a.lower().rsplit(".", 1)[-1] in pipeline.IMAGE_TYPES), None)
audio = next((a for a in args if a.lower().rsplit(".", 1)[-1] in pipeline.AUDIO_EXTS), None)

result = pipeline.analyze(policy, client,
                          [(Path(image).name, Path(image).read_bytes())] if image else [],
                          (Path(audio).name, Path(audio).read_bytes()) if audio else None,
                          vision_model=config.get("NEXUS_VISION_MODEL"), text_model=config.get("NEXUS_TEXT_MODEL"),
                          stt_model=config.get("NEXUS_STT_MODEL"), version=config.get("NEXUS_PROMPT_VERSION"),
                          stt_fallback_model=config.get("NEXUS_STT_FALLBACK_MODEL") or None)
print("ERRORS:", result["errors"] or "none")
print("NOTES:", result["notes"] or "none")
print("TRANSCRIPT:", result["transcript"])
print("FLAGS:", result["flags"] or "none")
print("REJECTED:", result["rejected"] or "none")
for f in result["findings"]:
    if f.evidence:
        print(f"  {f.clause} {f.label}: {f.status}  unverified={f.unverified}")
        for e in f.evidence:
            print("      evidence:", e)
try:
    mp3 = client.speak("This is a short test of the PolicyGuard audio briefing.", config.get("NEXUS_TTS_MODEL"),
                       config.get("NEXUS_TTS_VOICE"))
    Path("briefing_test.mp3").write_bytes(mp3)
    print("TTS OK: wrote briefing_test.mp3 (", len(mp3), "bytes )")
except NexusError as e:
    print("TTS FAILED:", e)
print("\nUSAGE:")
for u in client.usage:
    print("  ", u)
