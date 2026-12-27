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
- CI admission tests using synthetic policy and request files, with sockets disallowed during offline unit tests; the separate wire-level fixture uses only an ephemeral numeric loopback listener.

Request real integration feedback only if you've tried it or have a concrete reproducible use case. Report OS/Python version and synthetic metadata, never prompts, secrets, customer data, vulnerability details or private paths. Use SECURITY.md for security concerns.

## Installed-package Ollama-oriented preflight

Use a fresh Python virtual environment and install the verified pre-alpha package from PyPI (see [distribution verification](DISTRIBUTION.md)). The following can be run even without Ollama or a model file. Save as a local Python file and run it with the environment's Python:

```python
from localguard import evaluate

policy = {"models": ["qwen2.5:1.5b"], "port": 11434, "max_output_tokens": 256}
request = {"model": "qwen2.5:1.5b", "endpoint": "http://127.0.0.1:11434",
           "max_output_tokens": 128}
for candidate, expected in [
    (request, "ALLOW"),
    ({**request, "endpoint": "https://example.invalid"}, "ENDPOINT_DENIED"),
    ({**request, "model": "unknown"}, "MODEL_DENIED"),
    ({**request, "max_output_tokens": 257}, "LIMIT_EXCEEDED"),
]:
    decision = evaluate(policy, candidate)
    assert decision.reason == expected
    assert decision.allowed == (expected == "ALLOW")
    print(decision.reason)
```

Expected output, in order: ALLOW, ENDPOINT_DENIED, MODEL_DENIED, LIMIT_EXCEEDED. This was verified against the published wheel; it is not a live inference test.

For an existing Ollama installation, the operator can check installed model identifiers with `ollama ls` ([CLI reference](https://docs.ollama.com/cli)). Approve only deliberately selected local models; the illustrative model name above does not prove a model is installed or local. Follow Ollama's [cloud-disabling guidance](https://docs.ollama.com/faq#how-do-i-disable-ollamas-cloud-features) and confirm the restart/log status before any real integration, with separately enforced outbound restrictions. Do not modify a shared runtime without its operator's approval. No API key, cloud model, inference invocation or model download is needed for this walkthrough.

When wiring an existing client, use the checked model, fixed loopback origin and positive output cap from the exact same snapshot, reject override fields, and stop on any denial. For example, an Ollama-compatible Anthropic messages caller would map the checked cap to `max_tokens` as specified by [the API documentation](https://docs.ollama.com/api/anthropic-messages). Independently bound timeouts, request and response sizes, and prohibit redirects and remote fallback. The preflight does not perform or enforce these transport operations.

## Preparing a native Ollama request from source (offline)

From a checkout of this repository, run:

    python -m examples.ollama_prepare

Expected synthetic output:

    ALLOW prepared
    LIMIT_EXCEEDED not prepared
    ENDPOINT_DENIED not prepared

The example's `prepare_generate` function returns a decision and, on allow only, a frozen prepared request with immutable JSON bytes. It binds the checked model and loopback origin to a fixed `POST /api/generate` path and sets `stream: false` and `options.num_predict` from the checked positive output cap. No caller-supplied header, path or options override is accepted. See Ollama's [generate API](https://docs.ollama.com/api/generate) and [model parameters](https://docs.ollama.com/modelfile).

Prompts are limited to 16 KiB of UTF-8 and encoded bodies to 32 KiB. Invalid prompts and oversize bodies return a denial; the caller must own its input and avoid concurrent mutation while preparing. Do not log request bodies, prompts or full serialized objects: suppressing the body from the default representation does not make it secret.

This is a source-only illustrative adapter, not part of the published wheel's API. It does not open sockets, invoke Ollama or enforce runtime locality, billing, output limits, authentication or timeouts. A real dispatcher must use only the prepared origin, path, method and bytes; independently verify the local runtime, disable redirects and proxy substitution, prevent remote fallback, enforce outbound network restrictions, and bound connection/read times and response sizes. No live inference compatibility is claimed.

### Wire-level verification (no real Ollama needed)

From the repository root:

    python -m unittest discover -s tests -p "test_ollama_loopback.py" -v

The test suite opens a disposable HTTP server on an OS-assigned port bound only to `127.0.0.1`. It verifies that the exact prepared JSON arrives at the mock native generate endpoint, each rejected request constructs no HTTP connection, and the fixture's direct HTTP client does not follow a redirect. It uses synthetic input, shuts down the listener after each test, and has no external dependencies or live model calls. This test fixture is not a production dispatcher; its short socket timeout does not guarantee an overall deadline against a hostile server. An admission decision of ALLOW does not imply HTTP success.

A real runtime smoke test is a separate step: the operator must first confirm the local runtime and selected installed model, cloud-disabled configuration and outbound restrictions, using an isolated authorized test environment. Do not start or reconfigure an existing service, pull a model, or invoke inference just to run these checks. A mock test is not evidence of installed Ollama compatibility or independent adoption.

### If your application already uses the Ollama Python SDK

LocalGuard does not depend on that SDK or HTTPX. Do not assume an approved loopback origin alone configures a local-only client. In the [reviewed upstream SDK source](https://github.com/ollama/ollama-python/blob/93430ada283e8ea069ee157c749fd3985a6cda34/ollama/_client.py), the SDK enables redirect following by default, has no default timeout, and independently reads `OLLAMA_API_KEY` to construct an authorization header when none was supplied. HTTPX can also use environment-configured proxies by default.

For an existing client, explicitly supply the exact checked origin as `host`, set `follow_redirects=False` and `trust_env=False`, set finite connect/read/write/pool timeouts (see [HTTPX timeout documentation](https://www.python-httpx.org/advanced/timeouts/)), and never accept request-controlled client settings, proxy configuration, transport objects or headers. Run in an isolated environment without an ambient Ollama API key; `trust_env=False` affects [HTTPX environment settings](https://www.python-httpx.org/environment_variables/) but does not suppress the SDK's own key handling. Do not print credentials or modify global environment variables of a shared process.

In a socket-blocked mock-transport verification using the reviewed SDK source and HTTPX 0.28.1, a synthetic loopback redirect was followed with SDK defaults; supplying the explicit redirect and timeout settings rejected it, while a synthetic ambient key was still used. A clean environment removed that header. The external-looking mock destination was intercepted in memory; no external connection, credential, live model or real runtime was used. This is a dated observation of the pinned source (26 December 2026), not a certification of other versions.

Handle transport errors, including HTTPX timeouts, as failures with no remote fallback. A per-operation timeout is not an overall deadline, and regular SDK responses are not inherently subject to a caller's response-size cap. An application requiring those guarantees needs separate bounded transport, cancellation, and outbound controls. The source-only example above deliberately makes no SDK call.

## Practical pilot: gate a proposed local AI configuration before deployment

A CI or release-review job can treat the CLI as an offline configuration check. The **policy, check implementation and tool version must be controlled independently of the proposed change**. Never accept policy files, executable code or a workflow changed by an untrusted proposal as the authority for its own approval.

For a synthetic example, provision `trusted/policy.json` from an approved, independently controlled source:

```json
{"models":["example-model"],"port":11434,"max_output_tokens":64}
```

Place the candidate's metadata only in `proposed/request.json` at a fixed, operator-selected path:

```json
{"model":"example-model","endpoint":"http://127.0.0.1:11434","max_output_tokens":32}
```

In an isolated environment with a vetted and pinned LocalGuard installation, run from the parent directory:

    python -I -m localguard trusted/policy.json proposed/request.json

The process exits 0 only for ALLOW; a policy denial exits 1 and invalid input exits 2. Treat **any nonzero exit as a failed gate**. Do not convert failures into successful CI jobs or automatically run an alternative provider. For real CI, use an unprivileged job with independently pinned implementation, separate trusted policy, no credentials, no untrusted executable steps and no deployment permission; use trusted local regular-file paths. Keep the checked metadata bound to any later deployment/inference configuration, and repeat admission at runtime.

Verified from a clean isolated installation of a locally built, audited 0.1.0a1 wheel (no registry download, no model required):

| Candidate | Exit | Reason |
| --- | ---: | --- |
| Approved model, origin and cap | 0 | ALLOW |
| External origin | 1 | ENDPOINT_DENIED |
| Unapproved model | 1 | MODEL_DENIED |
| Cap 65 against trusted limit 64 | 1 | LIMIT_EXCEEDED |
| Unexpected fallback setting | 2 | INVALID_REQUEST |
| Malformed JSON, duplicate keys or missing file | 2 | INVALID_INPUT |

An additional negative control demonstrated why policy trust matters: a proposed policy increasing its own cap to 128 would allow the same request of 65 if used as authority; the independently fixed policy still rejects it. The library evaluates the policy it is supplied, not who owns or approved it. This pilot tests configuration admission only, not an actual deployment, service authentication, runtime locality or cost guarantee.
