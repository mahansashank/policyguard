"""From uploaded evidence to findings. Models extract; app/controls.py decides."""
import base64
import uuid

from . import controls, extract, guard
from .nexus import NexusError

MAX_IMAGE_BYTES = 5 * 1024 * 1024
MAX_AUDIO_BYTES = 10 * 1024 * 1024
MAX_DESCRIPTION_CHARS = 4000
IMAGE_TYPES = {"png": "image/png", "jpg": "image/jpeg", "jpeg": "image/jpeg", "webp": "image/webp"}
AUDIO_EXTS = {"wav", "mp3", "m4a", "ogg", "webm", "mp4", "mpeg", "mpga", "flac"}


def _ext(name):
    return name.rsplit(".", 1)[-1].lower() if "." in name else ""


def _sniff_image(data):
    if data[:8] == b"\x89PNG\r\n\x1a\n":
        return "image/png"
    if data[:3] == b"\xff\xd8\xff":
        return "image/jpeg"
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "image/webp"
    return None


def check_image(name, data):
    """Return (mime, None) if usable, otherwise (None, reason)."""
    if not data:
        return None, "the file is empty"
    if len(data) > MAX_IMAGE_BYTES:
        return None, f"larger than {MAX_IMAGE_BYTES // (1024 * 1024)} MB"
    if _ext(name) not in IMAGE_TYPES:
        return None, "unsupported type (use PNG, JPG or WEBP)"
    mime = _sniff_image(data)
    if mime is None:
        return None, "the content is not a valid PNG, JPG or WEBP image"
    return mime, None


def check_audio(name, data):
    if not data:
        return "the file is empty"
    if len(data) > MAX_AUDIO_BYTES:
        return f"larger than {MAX_AUDIO_BYTES // (1024 * 1024)} MB"
    if _ext(name) not in AUDIO_EXTS:
        return "unsupported type (use WAV, MP3, M4A, OGG or WEBM)"
    if len(data) < 1000:
        return "the recording is too short to contain speech"
    return None


def analyze(policy, client, images, audio, *, vision_model, text_model, stt_model="whisper-1", version="v1",
            stt_fallback_model=None, description=None):
    """images: [(filename, bytes)], audio: (filename, bytes) or None, description: optional typed text.

    Never raises for bad input or model trouble: problems are listed in `errors`, and a control with no
    usable evidence simply stays Needs review.
    """
    observations, rejected, flags, errors, sources, notes = [], [], [], [], [], []
    transcript = None
    description = (description or "").strip() or None

    for name, data in images:
        mime, problem = check_image(name, data)
        if problem:
            errors.append(f"Screenshot {name} was not analysed: {problem}.")
            continue
        try:
            out = extract.vision_observations(client, base64.b64encode(data).decode(), mime, vision_model, version, policy)
        except NexusError as e:
            errors.append(f"Screenshot {name} could not be analysed: {e}.")
            continue
        sources.append(name)
        acc, rej = controls.validate_observations(out["observations"], controls.SOURCE_SCREENSHOT, name)
        observations += acc
        rejected += rej
        texts = out["visible_text"] + [str(o.get("quote", "")) for o in out["observations"] if isinstance(o, dict)]
        flags += guard.screen_texts(texts, name)

    if audio is not None:
        name, data = audio
        problem = check_audio(name, data)
        if problem:
            errors.append(f"Voice note {name} was not analysed: {problem}.")
        else:
            try:
                try:
                    transcript = client.transcribe(data, name, model=stt_model)
                except NexusError as first:
                    if not stt_fallback_model:
                        raise
                    try:
                        transcript = client.transcribe_via_chat(data, name, stt_fallback_model)
                    except NexusError as second:
                        raise NexusError(f"{stt_model} failed ({str(first)[:110]}); fallback {stt_fallback_model} also failed "
                                         f"({str(second)[:110]})")
                    notes.append(f"Speech model {stt_model} failed ({str(first)[:90]}), so the transcript came from "
                                 f"{stt_fallback_model} instead.")
                if len(transcript.split()) < 3:
                    errors.append(f"Voice note {name} produced almost no text; it may be silent or unclear.")
                else:
                    out = extract.claim_observations(client, transcript, text_model, version, policy)
                    sources.append(name)
                    acc, rej = controls.validate_observations(out["observations"], controls.SOURCE_VOICE, name)
                    observations += acc
                    rejected += rej
                    flags += guard.screen_texts([transcript] + out["visible_text"], name)
            except NexusError as e:
                errors.append(f"Voice note {name} could not be analysed: {e}.")

    if description is not None:
        if len(description) > MAX_DESCRIPTION_CHARS:
            errors.append(f"The written description was not analysed: longer than {MAX_DESCRIPTION_CHARS} characters.")
        elif len(description.split()) < 3:
            errors.append("The written description was not analysed: it is too short to contain a claim.")
        else:
            try:
                out = extract.claim_observations(client, description, text_model, version, policy)
                sources.append("written description")
                acc, rej = controls.validate_observations(out["observations"], controls.SOURCE_WRITTEN, "written description")
                observations += acc
                rejected += rej
                flags += guard.screen_texts([description] + out["visible_text"], "written description")
            except NexusError as e:
                errors.append(f"The written description could not be analysed: {e}.")

    if not images and audio is None and description is None:
        errors.append("No evidence was submitted.")

    # Flags can come from the same text twice (transcript and quote); keep one per source and text.
    seen, unique_flags = set(), []
    for f in flags:
        key = (f["source"], f["text"])
        if key not in seen:
            seen.add(key)
            unique_flags.append(f)

    findings = controls.evaluate(policy, observations)
    if errors:
        for f in findings:
            if not f.evidence:
                f.reasons.append("Some evidence could not be analysed (see the errors list), so this is not a confirmed absence.")
    return {"submission_id": "SUB-" + uuid.uuid4().hex[:8].upper(), "findings": findings, "flags": unique_flags,
            "rejected": rejected, "errors": errors, "notes": notes, "transcript": transcript, "description": description, "sources": sources,
            "prompt_version": version}
