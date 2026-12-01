"""Feature schema v1 — Python mirror of the app's FeatureExtractor.

The single written definition lives in the PAKAT-App repo
(core/domain .../aicore/FeatureExtractor.kt); this module implements
it identically for training. The shared golden-vector file
(feature-golden.json) cross-checks both implementations.

Layout: hashed word unigrams/bigrams + character 3-5 grams
(FNV-1a 32-bit into 2^18 buckets, counts, L2-normalized), then eight
fixed structural features in [0, 1]. Text handling is BMP-only,
matching the Kotlin UTF-16 iteration for Persian/Latin text.
"""
import math
import re

SCHEMA_VERSION = 1
HASH_BUCKETS = 262144

IDX_URL_COUNT = HASH_BUCKETS + 0
IDX_DIGIT_RATIO = HASH_BUCKETS + 1
IDX_HAS_SHORTENER = HASH_BUCKETS + 2
IDX_LEN_BUCKET = HASH_BUCKETS + 3
IDX_SENDER_PERSON = HASH_BUCKETS + 4
IDX_SENDER_ALPHA = HASH_BUCKETS + 5
IDX_SENDER_BULK = HASH_BUCKETS + 6
IDX_SENDER_OTHER = HASH_BUCKETS + 7
TOTAL_DIM = HASH_BUCKETS + 8

SHORTENERS = ["bit.ly", "tinyurl.com", "is.gd", "cutt.ly", "rb.gy"]
BULK_PREFIXES = ["989000", "983000", "985000", "3000", "5000"]


def normalize(text: str) -> str:
    out = []
    for ch in text:
        o = ord(ch)
        if 0x660 <= o <= 0x669:
            out.append(chr(ord("0") + o - 0x660))
        elif 0x6F0 <= o <= 0x6F9:
            out.append(chr(ord("0") + o - 0x6F0))
        elif ch == "ي":
            out.append("ی")
        elif ch == "ك":
            out.append("ک")
        elif ch == "ى":
            out.append("ی")
        elif ch == "ة":
            out.append("ه")
        elif ch in ("‌", "‍"):
            out.append(" ")
        elif ch == "ـ":
            pass
        else:
            out.append(ch.lower())
    return re.sub(r"\s+", " ", "".join(out)).strip()


def sender_kind(address: str) -> str:
    if any(ch.isalpha() for ch in address):
        return "ALPHANUMERIC"
    digits = "".join(ch for ch in address if ch.isdigit())
    if any(digits.startswith(p) for p in BULK_PREFIXES):
        return "BULK"
    return "PERSON" if len(digits) >= 10 else "OTHER"


def fnv1a(text: str) -> int:
    h = 0x811C9DC5
    for b in text.encode("utf-8"):
        h ^= b
        h = (h * 0x01000193) & 0xFFFFFFFF
    return h


def _bucket(key: str) -> int:
    return (fnv1a(key) & 0x7FFFFFFF) % HASH_BUCKETS


def _count_occurrences(text: str, needle: str) -> int:
    count, start = 0, 0
    while True:
        found = text.find(needle, start)
        if found < 0:
            return count
        count += 1
        start = found + len(needle)


def extract(body: str, sender_address: str) -> dict:
    normalized = normalize(body)
    counts = {}

    def add(key: str):
        idx = _bucket(key)
        counts[idx] = counts.get(idx, 0.0) + 1.0

    tokens = [t for t in normalized.split(" ") if t]
    for token in tokens:
        add("w:" + token)
    for i in range(len(tokens) - 1):
        add("w:" + tokens[i] + " " + tokens[i + 1])
    if normalized:
        for n in (3, 4, 5):
            if len(normalized) < n:
                break
            for i in range(len(normalized) - n + 1):
                add("c:" + normalized[i:i + n])

    norm = math.sqrt(sum(v * v for v in counts.values()))
    features = {}
    if norm > 0:
        for idx, value in counts.items():
            features[idx] = value / norm

    url_count = (
        _count_occurrences(normalized, "http://")
        + _count_occurrences(normalized, "https://")
        + _count_occurrences(normalized, "www.")
    )
    features[IDX_URL_COUNT] = min(url_count, 3) / 3.0
    digit_count = sum(1 for ch in normalized if ch.isdigit())
    features[IDX_DIGIT_RATIO] = digit_count / len(normalized) if normalized else 0.0
    features[IDX_HAS_SHORTENER] = 1.0 if any(s in normalized for s in SHORTENERS) else 0.0
    features[IDX_LEN_BUCKET] = min(len(normalized) // 50, 4) / 4.0
    kind_index = {
        "PERSON": IDX_SENDER_PERSON,
        "ALPHANUMERIC": IDX_SENDER_ALPHA,
        "BULK": IDX_SENDER_BULK,
        "OTHER": IDX_SENDER_OTHER,
    }[sender_kind(sender_address)]
    features[kind_index] = 1.0
    return features
