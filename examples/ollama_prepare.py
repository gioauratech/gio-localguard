"""Source-only example: prepare a bounded Ollama generate request offline.

No transport, model invocation, or paid fallback. Callers own runtime safety.
"""
from dataclasses import dataclass, field
import json

from localguard import Decision, evaluate

MAX_PROMPT_BYTES = 16 * 1024
MAX_BODY_BYTES = 32 * 1024


@dataclass(frozen=True, slots=True)
class PreparedGenerate:
    origin: str
    body: bytes = field(repr=False)
    path: str = field(default="/api/generate", init=False)
    method: str = field(default="POST", init=False)
    content_type: str = field(default="application/json", init=False)


def prepare_generate(policy, request, prompt):
    """Return (decision, prepared request or None); never open a socket.

    Inputs must be ordinary JSON-shaped data owned by the caller. The
    operator must not modify policy/request concurrently while preparing.
    The resulting bytes are derived from the same checked metadata snapshot.
    """
    # Copy only the expected-size top-level request before evaluation.
    # Validated values are immutable strings/integers, not nested objects.
    snapshot = request.copy() if type(request) is dict and len(request) == 3 else request
    decision = evaluate(policy, snapshot)
    if not decision.allowed:
        return decision, None
    if type(prompt) is not str or len(prompt) > MAX_PROMPT_BYTES:
        return Decision(False, "INVALID_PROMPT"), None
    try:
        if len(prompt.encode("utf-8")) > MAX_PROMPT_BYTES:
            return Decision(False, "INVALID_PROMPT"), None
        body = json.dumps(
            {
                "model": snapshot["model"],
                "prompt": prompt,
                "stream": False,
                "options": {"num_predict": snapshot["max_output_tokens"]},
            },
            ensure_ascii=False,
            separators=(",", ":"),
        ).encode("utf-8")
    except UnicodeEncodeError:
        return Decision(False, "INVALID_PROMPT"), None
    if len(body) > MAX_BODY_BYTES:
        return Decision(False, "BODY_TOO_LARGE"), None
    return decision, PreparedGenerate(origin=snapshot["endpoint"], body=body)


def main():
    policy = {"models": ["example-model"], "port": 11434, "max_output_tokens": 128}
    request = {"model": "example-model", "endpoint": "http://127.0.0.1:11434",
               "max_output_tokens": 64}
    cases = (request, {**request, "max_output_tokens": 129},
             {**request, "endpoint": "http://example.invalid:11434"})
    for candidate in cases:
        decision, prepared = prepare_generate(policy, candidate, "Synthetic example")
        # Print only the fixed decision, not prompt or prepared body.
        print(decision.reason, "prepared" if prepared is not None else "not prepared")


if __name__ == "__main__":
    main()
