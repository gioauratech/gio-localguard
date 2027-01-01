# Distribution checklist

Pre-alpha 0.1.0a1 was published to [PyPI](https://pypi.org/project/gio-localguard/0.1.0a1/) on 25 December 2026. The [publishing workflow](https://github.com/gioauratech/gio-localguard/actions/runs/51817935993) passed both jobs. The production PyPI wheel was independently retrieved once for verification, matched the publishing log SHA-256 below, and installed in a fresh virtual environment outside the source checkout. Import, exact version, zero runtime dependencies and four synthetic decision cases passed.

    fd5fd5b57232b5ff46a64cb9a86656bde9f41e303c98d3fc84470d1acc8d8611  gio_localguard-0.1.0a1-py3-none-any.whl

Install the pre-release with:

    python -m pip install gio-localguard==0.1.0a1

The publishing workflow is manually dispatched on main only. The current trusted publisher uses GitHub owner and repository gioauratech/gio-localguard, workflow publish.yml and environment pypi. See [official PyPI guidance](https://docs.pypi.org/trusted-publishers/creating-a-project-through-oidc/). No API token or passwords in the repository. Protect the publishing environment; do not enable paid features. The workflow builds and tests the wheel in a separate unprivileged job, verifies its contents and isolated install, and only the publish job requests the short-lived OIDC credential. No pull-request or push upload triggers. Confirm the exact main commit and CI results before dispatching a new version. Do not re-upload a published version.

One maintainer verification does not demonstrate independent adoption. The package is pre-alpha and the integration is offline only.

## Before the next release (hardening candidate)

The existing pre-alpha version is immutable. Do not publish this branch or
reuse version 0.1.0a1. Any later version bump and publication require explicit
owner authorization and fresh review. The candidate workflow requires both
the manual confirmation and the full reviewed main commit SHA; a mismatch
fails before the build or OIDC-enabled publishing job can run. The build
checks out that exact workflow commit. CI and publish use the same reviewed
version-locked build tools from `.github/build-requirements.txt`. They install
only binary wheels and do not resolve extra dependencies. Exact versions do
not verify artifact integrity: a reviewed SHA-256 build dependency lock is
a separate future improvement. The pyproject build-system requirement is
still a compatibility range for external source builds.

Repository owner checklist (settings must be verified separately; these docs
cannot change GitHub account settings):

- Protect `main` with pull requests, required passing CI checks, no force pushes,
  no deletion, and no routine bypass. CI runs for all pull requests, including
  documentation-only changes, so the required matrix jobs are not skipped by
  path filters. Select the exact job names from a completed run.
- Configure environment `pypi` to allow deployments from `main` only. Require
  an independent reviewer if one is available; prevent self-review in that
  case. Verify the PyPI trusted-publisher binding matches this exact repository,
  workflow and environment. A confirmation string alone is not an approval
  boundary. Never dispatch a publishing workflow for a test.
- Enable private vulnerability reporting if available and verify the settings
  with the owner. Do not send vulnerability details through public issues.
- Conduct a clean isolated, local-only runtime test separately. Core metadata
  validation, CI success and a loopback mock do not establish real Ollama
  compatibility, cloud-disabled operation or billing enforcement.

No settings, published packages or production services are changed by this
source-only checklist.
