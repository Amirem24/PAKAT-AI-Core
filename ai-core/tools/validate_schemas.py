#!/usr/bin/env python3
"""Validate the shipped AI Core artefacts against the v1 JSON schemas.

Checks: the signed stable update index, the in-repo baseline rule pack,
and (when a .pakat-ai file is passed) a package's manifest + rules.
Exits non-zero on the first failure. Requires: jsonschema.
"""
import json
import sys
import zipfile
from pathlib import Path

from jsonschema import Draft202012Validator

ROOT = Path(__file__).resolve().parents[2]
SCHEMAS = ROOT / "ai-core" / "schemas"


def load_schema(name):
    with open(SCHEMAS / name, encoding="utf-8") as f:
        return Draft202012Validator(json.load(f))


def check(validator, doc, label):
    errors = sorted(validator.iter_errors(doc), key=lambda e: list(e.path))
    if errors:
        for e in errors:
            print(f"FAIL {label}: {list(e.path)}: {e.message}")
        sys.exit(1)
    print(f"OK   {label}")


def main():
    manifest_v = load_schema("manifest.schema.json")
    rules_v = load_schema("rules.schema.json")
    index_v = load_schema("update-index.schema.json")

    with open(ROOT / "updates/stable/ai-core.json", encoding="utf-8") as f:
        check(index_v, json.load(f), "updates/stable/ai-core.json")

    with open(ROOT / "ai-core/rules/baseline-fa-v1.json", encoding="utf-8") as f:
        check(rules_v, json.load(f), "ai-core/rules/baseline-fa-v1.json")

    if len(sys.argv) > 1:
        with zipfile.ZipFile(sys.argv[1]) as z:
            check(manifest_v, json.loads(z.read("manifest.json")), f"{sys.argv[1]}:manifest.json")
            check(rules_v, json.loads(z.read("rules/rules.json")), f"{sys.argv[1]}:rules/rules.json")
    print("All schema checks passed.")


if __name__ == "__main__":
    main()
