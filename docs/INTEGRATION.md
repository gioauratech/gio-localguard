# Integrating a local-first policy check

LocalGuard is an offline preflight check for request metadata, not a proxy. Begin by running the synthetic examples in the repository. They require no model downloads, API authentication or server.

    python -m localguard examples/policy.json examples/request.json
    python -m examples.dry_run

A caller maintains the trusted allowlist, origin/port, output cap and actual inference client. Before dispatching, evaluate an immutable snapshot of the intended metadata. If rejected, stop. Do not send the rejected request elsewhere. If allowed, any later transport still needs its own validated fixed URL, no redirects/proxy substitution, connection/read limits and outbound network controls. Never interpret the result as a guarantee that the downstream process is local or free.

## Example: offline script
```python
from localguard import evaluate

policy = {"models": ["example-model"], "port": 11434, "max_output_tokens": 256}
request = {"model": "example-model", "endpoint": "http://127.0.0.1:11434",
           "max_output_tokens": 128}
decision = evaluate(policy, request)
if not decision.allowed:
    raise SystemExit(decision.reason)
print(decision.reason)  # intentionally no transport, no real model
```

## Where it may help
- Before a local Ollama client dispatches an inference request. Ollama's documented default local listener is 127.0.0.1:11434. See [local FAQ](https://docs.ollama.com/faq). Verify the runtime and installed model independently; enforce outbound restrictions. The library does not change Ollama configuration.
- A self-hosted application's dry-run or configuration-review step. The tool is intentionally narrow; use a full gateway for routing, authentication, metering or concurrency. See [LiteLLM providers](https://docs.litellm.ai/docs/providers) for examples of a separate multi-provider gateway. No integration partnership or compatibility certification is implied.
- CI admission tests using synthetic policy and request files, with sockets disallowed during tests.

Request real integration feedback only if you've tried it or have a concrete reproducible use case. Report OS/Python version and synthetic metadata, never prompts, secrets, customer data, vulnerability details or private paths. Use SECURITY.md for security concerns.
