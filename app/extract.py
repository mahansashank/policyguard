"""The two model jobs: read a screenshot, read a transcript. Both return plain dicts that are then validated."""
from . import prompts
from .nexus import NexusError


def _clean(out):
    """Make sure the model's JSON has the two expected lists; anything else is an invalid response."""
    if not isinstance(out, dict):
        raise NexusError("model JSON was not an object")
    obs, texts = out.get("observations", []), out.get("visible_text", [])
    if not isinstance(obs, list):
        raise NexusError("model JSON 'observations' is not a list")
    if not isinstance(texts, list):
        texts = []
    return {"observations": obs, "visible_text": [str(t) for t in texts][:200]}


def vision_observations(client, b64_image, mime, model, version, policy):
    messages = prompts.vision_messages(version, b64_image, mime, policy)
    return _clean(client.chat_json(task="vision", model=model, messages=messages, max_tokens=1800))


def claim_observations(client, transcript, model, version, policy):
    messages = prompts.claim_messages(version, transcript, policy)
    return _clean(client.chat_json(task="claims", model=model, messages=messages, max_tokens=600))
