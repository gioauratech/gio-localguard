# Changelog

## 0.1.0.dev0 — pre-alpha development candidate
- Offline fail-closed policy evaluation for exact numeric loopback origins, approved models and request caps.
- Bounded two-file JSON CLI with fixed decision codes; reject duplicate keys and malformed types.
- Reject symlinks and known special files; recheck descriptor identity.
- Synthetic dry-run example and adversarial test suite. No live inference, paid or network calls.
- No stable API promise; public registry publication is not part of this candidate.

## 0.1.0a1 — distribution candidate
- Isolated wheel install and metadata checks on the CI matrix.
- Manual, fail-gated PyPI trusted-publishing workflow; the first upload requires maintainer account setup and an explicit run.
