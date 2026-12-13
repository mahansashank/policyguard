import requests
from app import config
from app.nexus import NexusClient


def main():
    base, key = config.api_settings()

    r = requests.get(
        base.rstrip("/") + "/models",
        headers={"Authorization": f"Bearer {key}"},
        timeout=30,
    )

    print("Available Nexus models:")
    print([m["id"] for m in r.json().get("data", [])])

    try:
        with open("sample.wav", "rb") as f:
            audio_bytes = f.read()

        result = NexusClient(base, key).transcribe(
            audio_bytes,
            "sample.wav",
        )

        print("Transcription result:")
        print(result)

    except Exception as e:
        print("whisper-1 error:", e)


if __name__ == "__main__":
    main()
