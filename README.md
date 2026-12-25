# GIO LocalGuard

A small offline policy evaluation tool. It never sends requests. It checks whether an intended inference request matches a trusted local-only configuration.

Python 3.11+ (standard library at runtime). Source tests and synthetic CLI checks have passed on GitHub-hosted Linux and Windows for Python 3.11 and 3.13; Linux Python 3.12 passed local tests. Some OS-specific tests may skip where the underlying feature is unavailable. See [CI results](https://github.com/gioauratech/gio-localguard/actions). Pre-alpha 0.1.0a1 is [published on PyPI](https://pypi.org/project/gio-localguard/0.1.0a1/). The published wheel was downloaded from PyPI, matched against its publishing-job SHA-256, installed in an isolated environment with no dependencies, and exercised outside the checkout. See [distribution verification](docs/DISTRIBUTION.md).

## Quick start

    python -m pip install gio-localguard==0.1.0a1
    python -c "from localguard import evaluate; print(evaluate({'models':['qwen2.5:1.5b'],'port':11434,'max_output_tokens':256},{'model':'qwen2.5:1.5b','endpoint':'http://127.0.0.1:11434','max_output_tokens':128}).reason)"

Expected output: `ALLOW`. This is synthetic, offline metadata; no model is downloaded or contacted. See the [Ollama preflight walkthrough](docs/INTEGRATION.md#installed-package-ollama-oriented-preflight) for denial examples.

For source development, from the checkout run:

    python -m unittest discover -s tests -v
    python -m localguard examples/policy.json examples/request.json
    python -m examples.dry_run

Policy has exactly models (unique approved model identifiers), port (1–65535 integer), max_output_tokens (1–32768 integer).
Request has exactly model, endpoint and max_output_tokens. The endpoint must exactly equal http://127.0.0.1:PORT or http://[::1]:PORT with the configured port. No DNS, alternative IP syntax, passwords, paths, fragments, or query strings. Model identifiers use ASCII alphanumeric characters, dot, underscore, colon and hyphen; names with a cloud token are rejected as a heuristic. JSON inputs must be trusted local regular-file paths, at most 16 KiB each; symlinks, known special files, duplicate object keys, deep nesting (over 8 levels of child values) and non-finite numbers are refused. File identity is rechecked on opening. This is not a filesystem sandbox.

Exit status: 0 allowed, 1 well-formed but denied, 2 invalid input. Decisions contain only allowed and reason. Import localguard.evaluate(policy, request) for the same checks without any file reads.

**Not a firewall, gateway, inference client, quota manager, or billing guarantee.** A local service may itself forward traffic to a remote model. Configure the runtime to disable cloud/local forwarding and enforce outbound network policy independently. The tool does not validate that an installed model is local, enforce token generation, reserve quota, intercept traffic, or attest to provider terms. Never launch a paid or remote fallback on denial. Trusted callers must use the same checked input before executing any request and disallow redirects in their transport.

Pre-alpha development software. See LICENSE for the MIT license. This standalone package uses synthetic examples only and has no runtime dependencies. It has not been independently security-audited.

See [integration notes](docs/INTEGRATION.md) for a dry-run example and deployment boundaries, [SECURITY.md](SECURITY.md) for the threat model, [CONTRIBUTING.md](CONTRIBUTING.md) for tests and contribution guidelines, and [CHANGELOG.md](CHANGELOG.md) for development history. Real-world use cases and reproducible non-security bugs are welcome through [Issues](https://github.com/gioauratech/gio-localguard/issues).
