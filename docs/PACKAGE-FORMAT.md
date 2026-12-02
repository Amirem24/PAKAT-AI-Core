# PAKAT AI Core — Package Format

Public contract between this repository and the PAKAT app (spec 02 §10.4, §10.5, §11).
The versioned JSON schemas live in [`/ai-core/schemas/`](../ai-core/schemas/)
(`manifest.schema.json`, `rules.schema.json`, `update-index.schema.json`;
validate shipped artefacts with `ai-core/tools/validate_schemas.py`). This
document remains the normative description of the layout and the app-side
validation order.

## Package layout (`.pakat-ai` file)

Format v1 (release 1.0.0) carried rules only. Format v2 (release
1.1.0, app M3b) adds the ML artefact set for the `pakat-linear-1`
runtime — a linear model over hashed n-gram features (spec 02
§5.2's fastText-like option), so the model is data, not a binary
blob:

```text
pakat-ai-core-1.1.0.pakat-ai
  manifest.json                     # product, version, versionCode, keyId,
                                    # minAppVersionCode, changelog, files[]
  rules/
    rules.json                      # the rule pack (always present)
  model/
    model.json                      # both linear heads, sparse weights
  metadata/
    calibrator-params.json          # §8.2 calibrator + T_warning/T_quarantine
    personalization-limits.json     # D_max + profile schema window
  signatures/
    manifest.sig                    # Ed25519 detached signature over the
                                    # manifest bytes as stored
    digests.sha256                  # SHA-256 of manifest + payload files
```

The three ML files are **all-or-nothing**: a pack declaring any of
them must declare and carry all three, each passing the app's
strict parsers at install time, or the whole pack is rejected. A
rules-only pack remains valid. No executable files of any kind are
permitted inside a package; every path is allowlisted by the app.

## Update index: `updates/stable/ai-core.json`

The app reads **only** this pointer file (never GitHub `/releases/latest`). Conceptual
shape (final fields defined by the schemas):

```json
{
  "product": "PAKAT_AI_CORE",
  "channel": "stable",
  "version": "1.2.3",
  "minAppVersion": "1.0.0",
  "maxAppVersion": null,
  "runtime": "litert",
  "runtimeCompatibility": "declared-runtime-compat-id",
  "protection": {
    "eligible": false,
    "precision": 0.971,
    "ci95": [0.962, 0.978],
    "evalDatasetRef": "evaluation/datasets/2026-11-fa-v3"
  },
  "packageUrl": "https://github.com/OWNER/REPO/releases/download/ai-v1.2.3/pakat-ai-core-1.2.3.pakat-ai",
  "packageSize": 12345678,
  "sha256": "hex-digest",
  "signature": "detached-signature-reference",
  "publishedAt": "2026-11-28T00:00:00Z",
  "changelog": ["…"]
}
```

The `protection` block is produced by the real evaluation of that release
(spec 02 §5.4): `eligible=false` means Advisory-only; the app will not even offer
Protective mode.

## Signature scheme (decided in spec v1.3.0)

- **Algorithm:** Ed25519, **detached** signature.
- **What is signed:** the byte representation of the **canonical** manifest.
  The signature field itself is not part of the signed payload (no self-referential
  signature loop). Canonicalization rules are identical in tooling and runtime.
- **Key identity:** a `key-id` travels with the signature metadata; the app ships
  fixed/rotatable public keys and selects by `key-id`.
- **Style:** minisign-inspired. Tooling and runtime implement the exact same
  canonicalization and verification.
- The public index `updates/stable/ai-core.json` is itself separately signed or
  protected by a valid trust chain.

## Validation order (enforced by the app, spec 02 §11)

1. Verify Ed25519 signature over the canonical manifest (by `key-id`).
2. Check `minAppVersion` / `maxAppVersion` / runtime compatibility — refuse cleanly
   on mismatch with a clear message.
3. Verify SHA-256 of all assets against `digests.sha256` **before** unpacking.
4. Enforce package size, file count, path traversal and compression ratio limits;
   schema-validate everything.
5. Write into a **staging directory**; never activate a half-downloaded package.
6. Load + smoke-test the model; schema/regex/size/reason-code-validate the rules.
7. **Atomic pointer swap** to the new version; keep the previous version until the
   new one is confirmed loaded (rollback path).
8. Reject downgrade/replay by policy.

## Failure behavior (spec 02 §13)

| Situation | Behavior |
|---|---|
| No internet / update off | keep using the last valid AI Core |
| Incomplete download | clean staging, keep previous version |
| Invalid signature/hash | reject package entirely, log locally |
| Incompatible with app | no install, clear requirement message |
| Model load failure | rollback to previous healthy version or baseline |
| Rules parse failure | reject package or fall back to previous healthy rule set |
| Crash after activation | recovery marker + rollback on next startup |
| `eligible=false` release | installs normally in Advisory mode; Protective not offered |
