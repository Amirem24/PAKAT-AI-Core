# Security Policy

## Reporting a vulnerability

Open a private security advisory on this repository (GitHub → Security → Report a
vulnerability) or contact the owner directly. Please do not open public issues for
suspected vulnerabilities in the signing scheme, package format or rules.

Include: affected component (manifest / package / rules / tooling), reproduction
steps or proof of concept, and impact assessment.

## Package integrity policy

The following are invariant security properties of the PAKAT AI Core distribution
(spec 02 §11). Reports that break any of them are treated as security issues:

1. Every release manifest is signed with **Ed25519** (detached signature over the
   canonical manifest bytes, minisign-style, with a `key-id`).
2. Every file inside a package must match `digests.sha256` (SHA-256) before unpacking.
3. Packages are schema-validated, size/count/path-traversal/compression-limited.
4. Files are staged before activation; activation is an atomic pointer swap with the
   previous version retained for rollback.
5. **Packages never contain executables** — no DEX, no APK, no scripts, no code
   (spec README principle 9).
6. Downgrade/replay to older releases is rejected by policy unless an explicitly
   allowed safe rollback.
7. Key rotation uses `key-id` with a compatibility transition period; old app builds
   are never silently orphaned.

## What will never be in this repository

- User SMS/MMS content, real phone numbers, OTPs, contact data
- Personal AI Profiles or personal feedback data of any user
- Backups, crash logs or reports containing message content
- Unlicensed datasets or datasets without defensible anonymization

## Update channel

Distribution is GitHub-only in v1 (owner decision, accepted risk R4 in the
implementation plan's Risk Register). If GitHub Releases are unavailable, the app
continues operating with the installed AI Core / bundled baseline — updates are
never a hard dependency for messaging.
