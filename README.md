# PAKAT AI Core

**Repository:** `PAKAT-AI-Core` — **Public from day one** (spec 01 §14.1, spec 02 §10.3).

On-device spam & phishing detection engine for [PAKAT](https://github.com/Amirem24) —
a privacy-first Android SMS/MMS app for Iran. This repository contains the declarative
rule sets, schemas, evaluation tooling and **Ed25519-signed update packages** that the
PAKAT app consumes without any credentials.

## Non-negotiables

1. **On-device only.** All inference runs on the user's phone. No message text, phone
   number, contact or personal profile ever leaves the device or enters this repository.
2. **No executable payloads.** Packages contain models, data and declarative rules only —
   never DEX, APK, scripts or any downloadable executable (spec README principle 9).
3. **Signed updates only.** Every release is Ed25519-signed (detached, minisign-style,
   with key-id); the app verifies signature, SHA-256 digests, schema and minimum app
   version before activation (spec 02 §11).
4. **No user data in this repo.** Training/evaluation data must be synthetic, licensed,
   or consented + anonymized and reviewed for publication risk (spec 02 §10.3).

## Release channel

- Tags: `ai-vMAJOR.MINOR.PATCH` — independent from the app's `app-v*` tags (spec 01 §14.5).
- Update index: [`updates/stable/ai-core.json`](updates/stable/ai-core.json) — created
  with the first release; the app never relies on `/releases/latest`.
- Downloads are anonymous — no token, no account (spec 01 §14.2).
- Protection modes: releases with `protection.eligible = false` work in **Advisory mode**
  only (labels/warnings); Protective mode (auto-quarantine) requires a release that
  passed the ≥98% precision gate (spec 02 §5.4, §10.4).

## Repository layout (spec 02 §10.3)

```text
/updates/stable/     ai-core.json — signed update pointer (appears with first release)
/ai-core/
  /baseline/         baseline rule pack bundled inside the app APK
  /rules/            declarative rules (rules.json, sender-patterns, url-indicators, lexicon-fa)
  /schemas/          versioned JSON schemas for package + rules + manifest
  /evaluation/       evaluation datasets/corpus refs + harness results (versioned)
  /tools/            labeling + evaluation harness (spec 02 §5.4)
  /model-cards/      model cards for published models
  /training/         publishable/licensed/synthetic or consented data only
/releases/           release metadata and source manifests; large binaries as Release assets
/docs/               PACKAGE-FORMAT.md, RELEASING.md
```

Large model binaries live in GitHub Release assets, not in Git history (spec 02 §10.3).

## Status

The AI Core engineering milestones are **M3a/M3b/M3c** in the implementation plan:
the first release (`ai-v0.1.0`, rules-complete for Advisory mode) lands with M3a.
Until then this repository holds the public contract: package format, signing scheme,
schemas and tooling plans.

## Documentation

- [docs/PACKAGE-FORMAT.md](docs/PACKAGE-FORMAT.md) — package layout, manifest, Ed25519 signature, digests, validation order
- [docs/RELEASING.md](docs/RELEASING.md) — release workflow, signing key policy, rotation
- [SECURITY.md](SECURITY.md) — vulnerability reporting and package integrity policy

## License

Not decided yet — tracked as open item 4 in the specification. Nothing from this
repository may be redistributed until a license is chosen.
