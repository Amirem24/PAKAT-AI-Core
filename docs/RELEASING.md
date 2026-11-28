# Releasing a PAKAT AI Core package

Operational runbook for `ai-vX.Y.Z` releases (spec 02 §12; spec 01 §14.5).
First release: `ai-v0.1.0` (M3a — rules-complete baseline for Advisory mode).

## Versioning

- Tag: `ai-vMAJOR.MINOR.PATCH` — this repository only, never the app repo.
- The user-visible version is exactly this triple; model/rules/tokenizer/schema
  versions are internal metadata (spec 02 §10.1).
- App releases (`app-v*`) and AI releases (`ai-v*`) never trigger each other's
  workflows (spec 02 §12 "جداسازی Workflow").

## Pre-release checklist

- [ ] Rules/manifest pass schema validation at the tagged commit.
- [ ] Unit tests green: normalization, rule engine, sender reputation, reason codes.
- [ ] Model evaluation run on the versioned corpus; `protection` block generated
      from the **real** result (never hand-edited) — `eligible=true` requires the
      ≥98% precision gate with CI on an independent dataset (spec 02 §5.4).
- [ ] Model size within budget (≤ 10 MB — spec 01 §16.1) and runtime compatibility
      declared.
- [ ] Package built; SHA-256 digests computed; canonical manifest signed (Ed25519,
      detached, minisign-style, with key-id).

## Release workflow (GitHub Actions, tag `ai-v*` only)

1. Checkout the exact tag commit.
2. Schema validation for rules/manifest.
3. Unit tests (normalization, rule engine, sender reputation, reason codes).
4. Model test/evaluation on the versioned corpus; generate the `protection` block.
5. Model size + runtime compatibility check.
6. Build the publishable package.
7. Compute SHA-256; build the manifest.
8. **Sign** the canonical manifest with Ed25519 (see signing policy below).
9. Create the GitHub Release with the tag and upload assets.
10. Update `updates/stable/ai-core.json` with the signed pointer.
11. Record release notes/changelog.

## Signing key policy (open item 5 — operational parts still open)

- The AI Core signing key and the APK signing key are **independent** (spec 01 §14.5).
- Preferred signing: outside the runner — a limited, auditable signing service or an
  offline environment. A long-lived private key must not sit in public CI by default.
- If GitHub Actions signs, the private key lives only in a tightly scoped secret with
  controlled runner access — never in the repo, never in artifacts.
- A secure **offline backup** of the key is mandatory before the first production
  release.
- Rotation: new `key-id` + compatibility transition period; app builds that only know
  the old key must not be silently orphaned (spec 02 §11.12).

## Data publication rules

Only publishable data enters this repository: synthetic, licensed, or consented and
strongly anonymized, with publication-risk review (spec 02 §10.3). Real user SMS,
numbers, OTPs, Personal AI Profiles and raw reports are never committed — enforced by
review and by the `.gitignore`.
