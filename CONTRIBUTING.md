# Contributing
This is a pre-alpha project released under the MIT license. Contributions should address a documented issue with a reproducible test. Avoid unnecessary changes, fake activity, generated volume and unrelated rewrites. Disclose material AI assistance and follow each upstream project's own policies. Only submit changes you have the right to contribute. Do not include secrets, customer data, private source/configuration or third-party code without permission.

Run offline checks from the package root:
    python -m unittest discover -s tests -v
    python -m examples.dry_run

For packaging with preinstalled build tools:
    python -m pip wheel --no-deps --no-build-isolation --no-index --wheel-dir wheelhouse .

CI and packaging infrastructure are separate from the dependency-free runtime. Do not publish packages or releases on behalf of the maintainers without their approval. Add tests for new reason codes and preserve the no-network property. Security issues should follow SECURITY.md; do not disclose details in public issues.
