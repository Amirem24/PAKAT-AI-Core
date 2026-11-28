# ai-core/ — content layout

Directories per spec 02 §10.3. Populated progressively — empty until the related
milestone work lands.

| Directory | Contents | Lands with |
|---|---|---|
| `baseline/` | baseline rule pack bundled in the app APK | M3a |
| `rules/` | declarative rules: `rules.json`, sender-patterns, url-indicators, lexicon-fa | M3a |
| `schemas/` | versioned JSON schemas (package, manifest, rules) | M3a (schema-first) |
| `evaluation/` | versioned evaluation corpora refs + harness results | M3b (harness from M3a) |
| `tools/` | labeling + evaluation harness (spec 02 §5.4) | M3b |
| `model-cards/` | model cards for published models | M3b |
| `training/` | publishable/licensed/synthetic or consented data **only** | M3b |

Hard rule: no user SMS, no real phone numbers, no OTPs, no Personal AI Profiles,
no crash reports containing message content — ever (spec 02 §10.3, SECURITY.md).
