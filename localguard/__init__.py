"""Offline admission checks. No transport or billing enforcement."""
import re
from dataclasses import dataclass

MAX_TOKENS = 32768
MAX_MODELS = 128
MODEL = re.compile(r"[a-zA-Z0-9][a-zA-Z0-9._:-]{0,127}", re.ASCII)
CLOUD = re.compile(r"(?:^|[._:-])cloud(?:$|[._:-])", re.IGNORECASE)

@dataclass(frozen=True)
class Decision:
    allowed: bool
    reason: str

def _integer(value, low, high):
    return type(value) is int and low <= value <= high

def _model(value):
    return type(value) is str and MODEL.fullmatch(value) is not None and CLOUD.search(value) is None

def _keys(value, expected):
    return type(value) is dict and value.keys() == expected

def evaluate(policy, request):
    """Return a reason code only; inputs must be ordinary JSON-shaped data."""
    if not _keys(policy, {"models", "port", "max_output_tokens"}):
        return Decision(False, "INVALID_POLICY")
    models, port, ceiling = policy["models"], policy["port"], policy["max_output_tokens"]
    if (type(models) is not list or not 1 <= len(models) <= MAX_MODELS
        or not all(_model(model) for model in models)
        or len(set(models)) != len(models)
        or not _integer(port, 1, 65535)
        or not _integer(ceiling, 1, MAX_TOKENS)):
        return Decision(False, "INVALID_POLICY")
    if not _keys(request, {"model", "endpoint", "max_output_tokens"}):
        return Decision(False, "INVALID_REQUEST")
    model, endpoint, amount = request["model"], request["endpoint"], request["max_output_tokens"]
    if not _model(model):
        return Decision(False, "INVALID_MODEL")
    if type(endpoint) is not str or len(endpoint) > 128:
        return Decision(False, "INVALID_ENDPOINT")
    if not _integer(amount, 1, MAX_TOKENS):
        return Decision(False, "INVALID_REQUEST")
    # Exact canonical origins: no DNS, alternative IP spellings, paths,
    # credentials, redirects, parsing ambiguities or request-selected ports.
    if endpoint not in (f"http://127.0.0.1:{port}", f"http://[::1]:{port}"):
        return Decision(False, "ENDPOINT_DENIED")
    if model not in models:
        return Decision(False, "MODEL_DENIED")
    if amount > ceiling:
        return Decision(False, "LIMIT_EXCEEDED")
    return Decision(True, "ALLOW")
