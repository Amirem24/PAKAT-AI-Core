# Ed25519 signing runbook (AI Core)

Operational companion to the signing policy in [RELEASING.md](RELEASING.md).
Scope: the AI Core package/index signing key only. The APK signing key is
independent and never handled here (spec 01 §14.5).

Current production key: key-id `pakat-ai-2026-1`. The private key is held by
the repository owner **outside any repository** (mode 0600, never committed,
never in CI). The app trusts it via the public key embedded in
`AiCoreInstaller.productionKeys()` in PAKAT-App, selected by key-id.

## 1. Key generation (offline)

Run on a machine that is not a CI runner:

```sh
openssl genpkey -algorithm ED25519 -out pakat-ai-YYYY-N-private.pem
chmod 600 pakat-ai-YYYY-N-private.pem
# Raw 32-byte public key, base64 — this is what the app embeds:
openssl pkey -in pakat-ai-YYYY-N-private.pem -pubout -outform DER | tail -c 32 | base64 -w0
```

Key-id format: `pakat-ai-<year>-<sequence>` (e.g. `pakat-ai-2026-1`).
Record the key-id and the public key in the release notes of the first
package signed with it; never record the private key anywhere in Git.

## 2. Offline backup

- At least one encrypted copy of the private key on offline media, stored
  separately from the working copy (e.g. `openssl enc -aes-256-cbc -salt`
  with a passphrase kept apart from the media, or an encrypted volume).
- Verify the backup restores and its public key matches the embedded one
  **before** the first production release signed with the key.
- Loss of the key = forced rotation (section 4) plus an app update; there
  is no recovery path by design.

## 3. Signing a release

Signing happens locally with the owner-held key, never in CI:

```sh
python3 ai-core/tools/build_release.py   # builds the package, signs the
                                         # manifest and the update index
                                         # with openssl, refuses to build
                                         # when the §5.4 precision gate fails
```

`build_release.py` signs: (a) the package manifest bytes as stored
(`signatures/manifest.sig`, detached), (b) the update index
(`updates/stable/ai-core.json.sig`, detached). Verify before publishing:

```sh
openssl pkeyutl -verify -pubin -inkey <public-key.pem> -rawin \
  -in updates/stable/ai-core.json -sigfile updates/stable/ai-core.json.sig
```

The app-side verification order is normative in PACKAGE-FORMAT.md
(signed index → package SHA-256 → manifest signature by key-id → per-file
digests → min-app-version → rule-pack smoke test → anti-downgrade →
staging → atomic swap).

## 4. Rotation

1. Generate the new key (section 1) with the next key-id.
2. Ship an app build whose `productionKeys()` contains **both** the old
   and the new public keys (overlap window). The installer selects by the
   manifest/index key-id, so old packages keep verifying.
3. After that app build is the effective minimum in the field, sign new
   packages and the index with the new key-id only.
4. In a later app build, remove the old public key. Packages signed with
   the old key stop installing at that point — acceptable only after the
   overlap window; never remove a key silently (spec 02 §11.12).

## 5. Compromise response

Assume the key is burned the moment exposure is suspected:

1. Stop signing; do not publish further packages with that key-id.
2. Generate a replacement key (section 1) and ship an app build that
   **removes the compromised key-id** and adds the new one — this is the
   only step that actually revokes trust, so it goes first.
3. Re-sign the update index with the new key and publish a new package;
   the app clears the installed pack's Protective eligibility marker on
   rollback, and packs signed by the burned key fail verification once
   the key is removed from the app.
4. Note the incident, the affected key-id and the fixed app version in
   the GitHub Release notes and in SECURITY.md's disclosure log.
