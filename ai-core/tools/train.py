"""PAKAT model trainer + calibrator + evaluation harness (spec 02 §5.4, §8.2).

Pipeline: dataset (2026-12-fa-v1) -> feature schema v1 -> two linear
heads (7-way category softmax + binary risk, fastText-like over
hashed n-grams) trained on the train split -> logistic calibrator
fitted on the validation split (thresholds also chosen there) ->
the full decision path evaluated ONCE on the untouched test split.

The gate (§5.4): precision >= 0.98 at T_quarantine on the test
split, reported with its 95% Wald interval and sample size. The
report's `protectionEligible` is the value the AI Core manifest
must carry — produced here, never hand-written.

Run: python3 train.py  (numpy only; deterministic, seed 20261201)
Outputs: ai-core/training/output/2026-12-v1/
"""
import json
import math
import os
import re
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from features import extract, normalize  # noqa: E402

ROOT = os.path.dirname(os.path.abspath(__file__))
DATASET_DIR = os.path.join(ROOT, "..", "evaluation", "datasets", "2026-12-fa-v1")
PACK_PATH = os.path.join(ROOT, "..", "rules", "baseline-fa-v1.json")
OUT_DIR = os.path.join(ROOT, "..", "training", "output", "2026-12-v1")
SEED = 20261201

CATEGORIES = ["PERSONAL", "BANKING_OTP", "SERVICE", "PROMOTION", "SCAM", "PHISHING", "UNKNOWN"]
DIM = 262152

# ---------------------------------------------------------------- rules mirror
URL_RE = re.compile(r"(?:https?://|www\.)[^\s<>\"'\]]+", re.I)
BARE_RE = re.compile(
    r"\b[a-z0-9-]+(?:\.[a-z0-9-]+)*\.(?:com|ir|net|org|io|me|ly|gy|gd|xyz|top|click|link|info|biz|online|site|shop|store)\b",
    re.I,
)
IR_SLDS = {"co", "ac", "gov", "org", "net", "id", "sch"}


def registrable(host):
    labels = [p for p in host.split(".") if p]
    if len(labels) < 2:
        return None
    if len(labels) >= 3 and labels[-1] == "ir" and labels[-2] in IR_SLDS:
        return ".".join(labels[-3:])
    return ".".join(labels[-2:])


def extract_domains(body):
    hosts = set()

    def add(host):
        if not host:
            return
        hosts.add(host)
        reg = registrable(host)
        if reg:
            hosts.add(reg)

    for match in URL_RE.finditer(body):
        value = match.group(0)
        host = value.split("://", 1)[-1] if "://" in value else value
        if host.startswith("www."):
            host = host[4:]
        host = host.split("/")[0].split("?")[0].split(":")[0].lower()
        add(host)
    for match in BARE_RE.finditer(body):
        add(match.group(0).lower())
    return hosts


def sender_pattern_matches(pattern, sender):
    regex = "^" + "".join(".*" if c == "*" else re.escape(c) for c in pattern) + "$"
    return re.match(regex, sender) is not None


def rule_features(pack, sender, body):
    """The calibrator's rule features — the same five values the app
    derives from RuleEvidence (documented in calibrator-params.json)."""
    normalized = normalize(body[:4000])
    domains = extract_domains(body)
    tokens = set(t for t in re.split(r"[^\w]+", normalized, flags=re.UNICODE) if t)
    # Kotlin splits on non-letter/non-digit; \w is the close mirror.
    tokens = set(re.findall(r"[^\W_]+", normalized, flags=re.UNICODE))
    threat = 0.0
    weak_sum = 0.0
    strong_sum = 0.0
    codes = set()
    for rule in pack["rules"]:
        match_type = rule["matchType"]
        pattern = rule["pattern"]
        if match_type == "EXACT":
            matched = normalize(pattern) in normalized
        elif match_type == "TOKEN":
            matched = normalize(pattern) in tokens
        elif match_type == "SENDER_PREFIX":
            matched = sender.strip().startswith(pattern)
        elif match_type == "SENDER_PATTERN":
            matched = sender_pattern_matches(pattern, sender.strip())
        elif match_type == "DOMAIN":
            matched = any(d == pattern or d.endswith("." + pattern) for d in domains)
        elif match_type == "REGEX_LIMITED":
            matched = re.search(pattern, normalized) is not None
        else:
            matched = False
        if matched:
            codes.add(rule["reasonCode"])
            if rule.get("threat"):
                threat = 1.0
            if rule.get("weak"):
                weak_sum += rule["weight"]
            else:
                strong_sum += rule["weight"]
    return {
        "threat": threat,
        "weakSum": min(weak_sum, 0.45),
        "strongSum": min(strong_sum, 1.0),
        "shortUrl": 1.0 if "SHORT_URL_DETECTED" in codes else 0.0,
        "optOut": 1.0 if "PROMOTIONAL_OPT_OUT_MARKER" in codes else 0.0,
        "prizeLang": 1.0 if "PRIZE_OR_URGENT_MONEY_LANGUAGE" in codes else 0.0,
    }


CAL_FEATURES = ["logitPml", "threat", "weakSum", "strongSum", "shortUrl", "optOut", "prizeLang"]


def prune(Wc, bc, wr, br, threshold=0.004, top_k=9000, risk_top_k=60000):
    """Drop near-zero weights and cap each vector's size BEFORE any
    calibration or evaluation: the harness must measure exactly the
    artefacts that ship, not the unpruned training state."""

    def prune_vec(vec):
        idx = np.where(np.abs(vec) > threshold)[0]
        if len(idx) > top_k:
            idx = idx[np.argsort(-np.abs(vec[idx]))[:top_k]]
        out = np.zeros_like(vec)
        out[idx] = vec[idx]
        return out

    Wc_out = np.stack([prune_vec(Wc[k]) for k in range(Wc.shape[0])])
    Wc_out[CATEGORIES.index("UNKNOWN")] = 0.0
    bc_out = bc.copy()
    bc_out[CATEGORIES.index("UNKNOWN")] = -30.0
    risk = np.zeros_like(wr)
    idx = np.where(np.abs(wr) > threshold)[0]
    if len(idx) > risk_top_k:
        idx = idx[np.argsort(-np.abs(wr[idx]))[:risk_top_k]]
    risk[idx] = wr[idx]
    return (Wc_out, bc_out, risk, br)

# ---------------------------------------------------------------- data


def load_split(name):
    path = os.path.join(DATASET_DIR, f"{name}.jsonl")
    rows = [json.loads(line) for line in open(path, encoding="utf-8")]
    xs, cats, risks = [], [], []
    for row in rows:
        feats = extract(row["body"], row["sender"])
        idx = np.fromiter(feats.keys(), dtype=np.int64)
        val = np.fromiter(feats.values(), dtype=np.float64)
        xs.append((idx, val))
        cats.append(CATEGORIES.index(row["category"]))
        risks.append(1 if row["risky"] else 0)
    return rows, xs, np.array(cats), np.array(risks, dtype=np.float64)


def scores(W, b, xs):
    out = np.zeros((len(xs), W.shape[0]))
    for i, (idx, val) in enumerate(xs):
        out[i] = W[:, idx] @ val + b
    return out


def train_softmax(xs, y, classes, epochs=60, lr=0.5, l2=1e-5, seed=SEED):
    rng = np.random.default_rng(seed)
    W = np.zeros((classes, DIM))
    b = np.zeros(classes)
    mW = np.zeros_like(W); vW = np.zeros_like(W)
    mb = np.zeros_like(b); vb = np.zeros_like(b)
    n = len(xs)
    step = 0
    for epoch in range(epochs):
        order = rng.permutation(n)
        for start in range(0, n, 256):
            batch = order[start:start + 256]
            step += 1
            grad_W = np.zeros_like(W); grad_b = np.zeros(classes)
            for i in batch:
                idx, val = xs[i]
                s = W[:, idx] @ val + b
                s -= s.max()
                p = np.exp(s); p /= p.sum()
                p[y[i]] -= 1.0
                grad_b += p
                for k in range(classes):
                    np.add.at(grad_W[k], idx, p[k] * val)
            scale = 1.0 / len(batch)
            grad_W = grad_W * scale + l2 * W
            grad_b *= scale
            for arr, grad, m, v in ((W, grad_W, mW, vW), (b, grad_b, mb, vb)):
                m[:] = 0.9 * m + 0.1 * grad
                v[:] = 0.999 * v + 0.001 * grad * grad
                mhat = m / (1 - 0.9 ** step); vhat = v / (1 - 0.999 ** step)
                arr -= lr * mhat / (np.sqrt(vhat) + 1e-8)
    return W, b


def train_binary(xs, y, epochs=30, lr=0.6, l2=1e-5, seed=SEED + 1):
    rng = np.random.default_rng(seed)
    w = np.zeros(DIM); b = 0.0
    mw = np.zeros_like(w); vw = np.zeros_like(w)
    mb = 0.0; vb = 0.0
    n = len(xs)
    step = 0
    for epoch in range(epochs):
        order = rng.permutation(n)
        for start in range(0, n, 256):
            batch = order[start:start + 256]
            step += 1
            grad_w = np.zeros_like(w); grad_b = 0.0
            for i in batch:
                idx, val = xs[i]
                s = float(w[idx] @ val + b)
                p = 1.0 / (1.0 + math.exp(-max(-35.0, min(35.0, s))))
                d = p - y[i]
                grad_b += d
                np.add.at(grad_w, idx, d * val)
            scale = 1.0 / len(batch)
            grad_w = grad_w * scale + l2 * w
            grad_b *= scale
            mw[:] = 0.9 * mw + 0.1 * grad_w
            vw[:] = 0.999 * vw + 0.001 * grad_w * grad_w
            w -= lr * (mw / (1 - 0.9 ** step)) / (np.sqrt(vw / (1 - 0.999 ** step)) + 1e-8)
            mb = 0.9 * mb + 0.1 * grad_b
            vb = 0.999 * vb + 0.001 * grad_b * grad_b
            b -= lr * (mb / (1 - 0.9 ** step)) / (math.sqrt(vb / (1 - 0.999 ** step)) + 1e-8)
    return w, b


def sigmoid(x):
    return 1.0 / (1.0 + np.exp(-np.clip(x, -35, 35)))


def logit(p):
    p = np.clip(p, 1e-6, 1 - 1e-6)
    return np.log(p / (1 - p))


# ---------------------------------------------------------------- main


def main():
    pack = json.load(open(PACK_PATH, encoding="utf-8"))
    _, xs_tr, cat_tr, risk_tr = load_split("train")
    rows_va, xs_va, cat_va, risk_va = load_split("validation")
    rows_te, xs_te, cat_te, risk_te = load_split("test")
    print(f"train {len(xs_tr)}  validation {len(xs_va)}  test {len(xs_te)}")

    print("training category head…")
    Wc, bc = train_softmax(xs_tr, cat_tr, len(CATEGORIES))
    print("training risk head…")
    wr, br = train_binary(xs_tr, risk_tr)

    Wc, bc, wr, br = prune(Wc, bc, wr, br)

    def pml(xs):
        return sigmoid(scores(wr.reshape(1, -1), np.array([br]), xs).ravel())

    def calibrator_matrix(rows, xs):
        p = pml(xs)
        feats = [rule_features(pack, r["sender"], r["body"]) for r in rows]
        M = np.zeros((len(rows), len(CAL_FEATURES)))
        M[:, 0] = logit(p)
        for j, name in enumerate(CAL_FEATURES[1:], start=1):
            M[:, j] = [f[name] for f in feats]
        return M, p

    # Calibrator: logistic regression by gradient descent (L2 = 1.0).
    Mva, _ = calibrator_matrix(rows_va, xs_va)
    coef = np.zeros(Mva.shape[1] + 1)
    X = np.hstack([np.ones((len(rows_va), 1)), Mva])
    for _ in range(400):
        p = sigmoid(X @ coef)
        grad = X.T @ (p - risk_va) / len(rows_va) + 1e-3 * np.r_[0.0, coef[1:]]
        coef -= 0.5 * grad
    # Monotonicity (§8.2): risk-evidence coefficients never negative.
    for j, name in enumerate(CAL_FEATURES, start=1):
        if name in ("threat", "weakSum", "strongSum", "shortUrl", "prizeLang"):
            coef[j] = max(coef[j], 0.0)
    print("calibrator coefficients:", dict(zip(["bias"] + CAL_FEATURES, np.round(coef, 4))))

    def p_final(rows, xs):
        M, _ = calibrator_matrix(rows, xs)
        X = np.hstack([np.ones((len(rows), 1)), M])
        return np.clip(sigmoid(X @ coef), 0.01, 0.99)

    pva = p_final(rows_va, xs_va)

    def precision_at(p, y, t):
        pred = p >= t
        tp = float(((pred == 1) & (y == 1)).sum())
        fp = float(((pred == 1) & (y == 0)).sum())
        return tp / (tp + fp) if tp + fp > 0 else 1.0, tp, fp

    t_quarantine = None
    for t in np.arange(0.50, 0.995, 0.01):
        prec, _, _ = precision_at(pva, risk_va, t)
        if prec >= 0.995:
            t_quarantine = round(float(t), 2)
            break
    if t_quarantine is None:
        t_quarantine = 0.99
    t_warning = None
    for t in np.arange(0.30, 0.995, 0.01):
        prec, _, _ = precision_at(pva, risk_va, t)
        if prec >= 0.90:
            t_warning = round(float(t), 2)
            break
    if t_warning is None:
        t_warning = 0.5
    print(f"thresholds from validation: T_warning={t_warning}  T_quarantine={t_quarantine}")

    # ---- test evaluation: the full decision path, once ----
    pte = p_final(rows_te, xs_te)
    prec, tp, fp = precision_at(pte, risk_te, t_quarantine)
    fn = float(((pte < t_quarantine) & (risk_te == 1)).sum())
    recall = tp / (tp + fn) if tp + fn > 0 else 0.0
    n_pred = tp + fp
    half = 1.96 * math.sqrt(prec * (1 - prec) / n_pred) if n_pred > 0 else 1.0
    gate = bool(prec >= 0.98 and (tp + fn) >= 750)
    bank_fp = sum(
        1 for i, r in enumerate(rows_te)
        if r["category"] == "BANKING_OTP" and pte[i] >= t_quarantine
    )
    service_fp = sum(
        1 for i, r in enumerate(rows_te)
        if r["category"] == "SERVICE" and pte[i] >= t_quarantine
    )

    cat_scores = scores(Wc, bc, xs_te)
    cat_pred = cat_scores.argmax(axis=1)
    per_category = {}
    confusion = {c: {d: 0 for d in CATEGORIES} for c in CATEGORIES}
    for i, r in enumerate(rows_te):
        confusion[r["category"]][CATEGORIES[cat_pred[i]]] += 1
    for ci, cname in enumerate(CATEGORIES):
        tp_c = float(((cat_pred == ci) & (cat_te == ci)).sum())
        fp_c = float(((cat_pred == ci) & (cat_te != ci)).sum())
        fn_c = float(((cat_pred != ci) & (cat_te == ci)).sum())
        per_category[cname] = {
            "precision": tp_c / (tp_c + fp_c) if tp_c + fp_c else 1.0,
            "recall": tp_c / (tp_c + fn_c) if tp_c + fn_c else 1.0,
            "support": int((cat_te == ci).sum()),
        }
    calibration = []
    for lo in np.arange(0.0, 1.0, 0.1):
        mask = (pte >= lo) & (pte < lo + 0.1)
        if mask.sum() > 0:
            calibration.append(
                {
                    "bucket": f"{lo:.1f}",
                    "count": int(mask.sum()),
                    "meanPredicted": float(pte[mask].mean()),
                    "empiricalRisky": float(risk_te[mask].mean()),
                }
            )

    report = {
        "datasetVersion": "2026-12-fa-v1",
        "featureSchemaVersion": 1,
        "testSamples": len(rows_te),
        "testRiskySamples": int(risk_te.sum()),
        "thresholds": {"tWarning": t_warning, "tQuarantine": t_quarantine},
        "gate": {
            "precisionAtQuarantine": prec,
            "ci95HalfWidth": half,
            "ci95Low": prec - half,
            "recallAtQuarantine": recall,
            "predictedPositive": int(n_pred),
            "requiredPrecision": 0.98,
            "requiredRiskySamples": 750,
            "passed": gate,
        },
        "falsePositivesAtQuarantine": {"BANKING_OTP": bank_fp, "SERVICE": service_fp},
        "perCategory": per_category,
        "confusion": confusion,
        "calibration": calibration,
        "protectionEligible": gate,
    }
    print(json.dumps(report["gate"], indent=1))
    print("banking FP:", bank_fp, " service FP:", service_fp)

    # ---- artefacts ----
    os.makedirs(OUT_DIR, exist_ok=True)

    def sparse(vec):
        idx = np.where(vec != 0.0)[0]
        return {
            "indices": [int(i) for i in idx],
            "values": [round(float(vec[i]), 5) for i in idx],
        }

    model = {
        "formatVersion": 1,
        "runtime": "pakat-linear-1",
        "featureSchemaVersion": 1,
        "categories": CATEGORIES,
        "categoryHead": {
            "bias": [round(float(x), 5) for x in bc],
            "weights": [sparse(Wc[k]) for k in range(len(CATEGORIES))],
        },
        "riskHead": {"bias": round(float(br), 5), "weights": sparse(wr)},
        "trainedOn": "2026-12-fa-v1",
        "trainSamples": len(xs_tr),
    }
    with open(os.path.join(OUT_DIR, "model.json"), "w", encoding="utf-8") as fh:
        json.dump(model, fh, ensure_ascii=False)
    calibrator = {
        "formatVersion": 1,
        "features": CAL_FEATURES,
        "senderRisk": "masked-unavailable in schema v1 (senders never cross dataset splits, so the coefficient is not estimable offline; spec 02 §8.2 mask rule)",
        "bias": round(float(coef[0]), 5),
        "coefficients": [round(float(x), 5) for x in coef[1:]],
        "tWarning": t_warning,
        "tQuarantine": t_quarantine,
        "fittedOn": "2026-12-fa-v1 validation split",
    }
    with open(os.path.join(OUT_DIR, "calibrator-params.json"), "w", encoding="utf-8") as fh:
        json.dump(calibrator, fh, ensure_ascii=False, indent=1)
    limits = {
        "formatVersion": 1,
        "dMax": 0.15,
        "profileSchemaVersion": 1,
        "featureSchemaVersion": 1,
        "compatibleFeatureSchemaMin": 1,
        "compatibleFeatureSchemaMax": 1,
    }
    with open(os.path.join(OUT_DIR, "personalization-limits.json"), "w", encoding="utf-8") as fh:
        json.dump(limits, fh, ensure_ascii=False, indent=1)
    with open(os.path.join(OUT_DIR, "evaluation-report.json"), "w", encoding="utf-8") as fh:
        json.dump(report, fh, ensure_ascii=False, indent=1)
    print("artefacts in", OUT_DIR)


if __name__ == "__main__":
    main()
