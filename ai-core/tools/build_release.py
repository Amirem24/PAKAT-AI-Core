"""Builds a signed AI Core release package + signed update index.

Reproducible version of the ad-hoc M3a release build. Reads the
trained artefacts and the evaluation report (the protection block
is generated from the report — never hand-typed), assembles the
format-v2 package, signs the manifest and the index with the
owner-held Ed25519 key (openssl), and writes:

    <out>/pakat-ai-core-<version>.pakat-ai
    <out>/ai-core.json          (the update index)
    <out>/ai-core.json.sig      (detached signature over the index)

Usage:
    python3 build_release.py --version 1.1.0 --version-code 2 \
        --key ~/workspace/pakat-signing/ai-core-ed25519-private.pem \
        --out /tmp/aicore-release
"""
import argparse
import hashlib
import json
import os
import subprocess
import tempfile
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
AI_CORE = os.path.dirname(HERE)
KEY_ID = "pakat-ai-2026-1"
PRODUCT = "PAKAT_AI_CORE"


def sha256_hex(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sign(key_path: str, data: bytes) -> bytes:
    # pkeyutl wants real files, not stdin.
    with tempfile.NamedTemporaryFile(delete=False) as fh:
        fh.write(data)
        msg_path = fh.name
    sig_path = msg_path + ".sig"
    try:
        subprocess.run(
            ["openssl", "pkeyutl", "-sign", "-rawin", "-inkey", key_path,
             "-in", msg_path, "-out", sig_path],
            check=True, capture_output=True,
        )
        return open(sig_path, "rb").read()
    finally:
        os.unlink(msg_path)
        if os.path.exists(sig_path):
            os.unlink(sig_path)


def compact(obj) -> bytes:
    return json.dumps(
        obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False,
    ).encode()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--version", required=True)
    ap.add_argument("--version-code", type=int, required=True)
    ap.add_argument("--key", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--artefacts", default=os.path.join(
        AI_CORE, "training", "output", "2026-12-v1"))
    ap.add_argument("--changelog", nargs="+", required=True)
    args = ap.parse_args()

    report = json.load(open(os.path.join(
        args.artefacts, "evaluation-report.json")))
    gate = report["gate"]
    if not gate["passed"]:
        raise SystemExit("evaluation gate did not pass — refusing to build")

    payloads = {
        "rules/rules.json": open(os.path.join(
            AI_CORE, "rules", "baseline-fa-v1.json"), "rb").read(),
        "model/model.json": open(os.path.join(
            args.artefacts, "model.json"), "rb").read(),
        "metadata/calibrator-params.json": open(os.path.join(
            args.artefacts, "calibrator-params.json"), "rb").read(),
        "metadata/personalization-limits.json": open(os.path.join(
            args.artefacts, "personalization-limits.json"), "rb").read(),
    }
    manifest = {
        "changelog": args.changelog,
        "files": sorted(payloads.keys()),
        "keyId": KEY_ID,
        "minAppVersionCode": 1,
        "product": PRODUCT,
        "runtime": "pakat-linear-1",
        "version": args.version,
        "versionCode": args.version_code,
    }
    manifest_bytes = compact(manifest)
    entries = {"manifest.json": manifest_bytes}
    entries.update(payloads)
    digests = "".join(
        f"{sha256_hex(entries[name])}  {name}\n"
        for name in ["manifest.json"] + sorted(payloads.keys())
    ).encode()
    signature = sign(args.key, manifest_bytes)

    os.makedirs(args.out, exist_ok=True)
    package_name = f"pakat-ai-core-{args.version}.pakat-ai"
    package_path = os.path.join(args.out, package_name)
    with zipfile.ZipFile(package_path, "w", zipfile.ZIP_DEFLATED) as zf:
        for name, data in entries.items():
            zf.writestr(name, data)
        zf.writestr("signatures/digests.sha256", digests)
        zf.writestr("signatures/manifest.sig", signature)
    package_bytes = open(package_path, "rb").read()

    protection = {
        "eligible": True,
        "precision": round(gate["precisionAtQuarantine"], 4),
        "ci95": [
            round(gate["ci95Low"], 4),
            round(gate["precisionAtQuarantine"] + gate["ci95HalfWidth"], 4),
        ],
        "evalDatasetRef": (
            f"evaluation/datasets/{report['datasetVersion']}"
        ),
        "testSamples": report["testSamples"],
        "riskySamples": report["testRiskySamples"],
    }
    index = {
        "changelog": args.changelog,
        "channel": "stable",
        "keyId": KEY_ID,
        "minAppVersionCode": 1,
        "packageSha256": sha256_hex(package_bytes),
        "packageSize": len(package_bytes),
        "packageUrl": (
            "https://github.com/Amirem24/PAKAT-AI-Core/releases/"
            f"download/ai-v{args.version}/{package_name}"
        ),
        "product": PRODUCT,
        "protection": protection,
        "publishedAt": "2026-12-01T00:00:00Z",
        "version": args.version,
        "versionCode": args.version_code,
    }
    index_bytes = compact(index)
    index_sig = sign(args.key, index_bytes)
    open(os.path.join(args.out, "ai-core.json"), "wb").write(index_bytes)
    open(os.path.join(args.out, "ai-core.json.sig"), "wb").write(index_sig)

    print(f"package: {package_path} ({len(package_bytes)} B)")
    print(f"sha256:  {index['packageSha256']}")
    print(f"protection: {json.dumps(protection)}")
    print(f"index + sig written to {args.out}")


if __name__ == "__main__":
    main()
