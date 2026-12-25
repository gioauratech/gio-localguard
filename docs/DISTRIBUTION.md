# Distribution checklist
The development candidate is 0.1.0a1. PyPI package name is gio-localguard; availability is not guaranteed until the first successful upload. No registry release has been claimed yet.

The publishing workflow is manually dispatched on main only. A maintainer must first register a pending trusted publisher in PyPI account settings, using the GitHub owner and repository gioauratech/gio-localguard, workflow publish.yml and environment pypi. Use https://docs.pypi.org/trusted-publishers/creating-a-project-through-oidc/ for the official setup. No API token or passwords in the repository. Protect the publishing environment before use; do not enable paid features. The workflow builds and tests the wheel in a separate unprivileged job, verifies its contents and isolated install, and only the publish job requests the short-lived OIDC credential. No pull-request or push upload triggers. Confirm the exact main commit and CI results before dispatching.

After verified publication, users may install the pre-release with:
    python -m pip install gio-localguard==0.1.0a1

Until then, run from the source checkout following README.md. Do not claim a registry download or installed users until verified.
