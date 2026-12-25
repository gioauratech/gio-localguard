# Distribution checklist

Pre-alpha 0.1.0a1 was published to [PyPI](https://pypi.org/project/gio-localguard/0.1.0a1/) on 25 December 2026. The [publishing workflow](https://github.com/gioauratech/gio-localguard/actions/runs/51817935993) passed both jobs. The production PyPI wheel was independently retrieved once for verification, matched the publishing log SHA-256 below, and installed in a fresh virtual environment outside the source checkout. Import, exact version, zero runtime dependencies and four synthetic decision cases passed.

    fd5fd5b57232b5ff46a64cb9a86656bde9f41e303c98d3fc84470d1acc8d8611  gio_localguard-0.1.0a1-py3-none-any.whl

Install the pre-release with:

    python -m pip install gio-localguard==0.1.0a1

The publishing workflow is manually dispatched on main only. The current trusted publisher uses GitHub owner and repository gioauratech/gio-localguard, workflow publish.yml and environment pypi. See [official PyPI guidance](https://docs.pypi.org/trusted-publishers/creating-a-project-through-oidc/). No API token or passwords in the repository. Protect the publishing environment; do not enable paid features. The workflow builds and tests the wheel in a separate unprivileged job, verifies its contents and isolated install, and only the publish job requests the short-lived OIDC credential. No pull-request or push upload triggers. Confirm the exact main commit and CI results before dispatching a new version. Do not re-upload a published version.

One maintainer verification does not demonstrate independent adoption. The package is pre-alpha and the integration is offline only.
