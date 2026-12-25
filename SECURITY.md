# Security and limits
This package validates admission metadata offline. It performs no inference, transport, API authentication, billing, quota reservation, or network enforcement. It is not a firewall. A local service may route onward or serve a remote model, so the operator must configure local-only inference and separately enforce outbound access. Use exact validated input in any subsequent caller, disable redirects and do not fall back to a remote service on denial.

## Threats and controls
- External URL/SSRF-like input: exact equality against numeric loopback origins and operator's fixed port. No DNS, URL parsing coercion or HTTP call.
- Invalid model/cap and unexpected keys: strict JSON shape, bounded identifiers, integers excluding booleans, exact allowlist, no prompts accepted.
- Malformed or resource-heavy input: 16 KiB per CLI file, strict UTF-8/JSON, duplicate-key rejection, explicit nesting bound and parse-error handling. Known special files and symlinks rejected; descriptor identity rechecked. Trusted operator must pick local paths. No protection from hostile filesystem, network mounts or malicious in-process Python objects.
- Accidental secret disclosure: fixed reason codes; no configuration, paths, examples containing real credentials, or user prompts in output. Do not supply actual secrets.
- Model labels: cloud-like names rejected heuristically, not proof of local execution. Hardware/power costs and downstream billing cannot be verified.
- TOCTOU: this library cannot bind downstream transport to its decision or prevent policy/request mutations after evaluation. Do not treat it as a security boundary against a hostile host.
- Report suspected vulnerabilities using the repository's Security tab and private vulnerability reporting when enabled. If no private reporting option is shown, request that the maintainer enable one without disclosing vulnerability details in a public issue. Do not post vulnerability details publicly.

The code is pre-release, with no external security assessment yet.
