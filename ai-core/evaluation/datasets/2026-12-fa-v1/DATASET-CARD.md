# Dataset Card — 2026-12-fa-v1

**What this is.** A synthetic, template-authored Persian SMS dataset
for training and evaluating PAKAT's on-device classifier (spec 02
§5.4). Every label is assigned by construction: each of the 114
templates belongs to exactly one category, and the risk label is a
property of the template's slice (legitimate promotion is *not*
risk; abusive bulk promotion, scams and phishing are).

**Why synthetic.** No real user messages may enter this repository
(privacy rules, spec 02 §6.3/§9). Synthetic data keeps the pipeline
fully auditable and reproducible. The cost is realism: metrics on
this dataset are laboratory numbers (§5.4 says the same about the
gate itself). A future version can add consented, redacted real
data through the same JSONL format without code changes.

**Slices (§5.4 coverage).** Personal chat; banking/OTP from ten
bank personas and several formats; operator, government, postal,
delivery, payment and appointment services; legitimate promotions
with لغو11 opt-out; abusive bulk promotions; prize/loan/crypto/job
scams; fake-bank/operator/delivery/government phishing; mixed
Persian/English, Persian-digit variants, ZWNJ variation and small
typos (seeded augmentation).

**Splits and leakage control.** Templates are assigned to splits
stratified by category (train 55% / validation 17% / test 28%).
Sender pools are split-local by construction — bank and service
identities are partitioned across splits, and phone/bulk numbers
are generated disjointly per split — so no template, no sender and
no body text appears in two splits. The generator asserts all
three properties on every run.

**Sizes (seed 20261201).** Train 3,358 (1,890 risky);
validation 1,069 (420 risky — the calibrator's fitting set);
test 1,633 (764 risky — the untouched gate set, meeting §5.4's
~750-sample requirement for a ±1% confidence interval at 98%
precision).

**Regeneration.** `python3 ai-core/tools/generate_dataset.py`
reproduces these exact files from the seed. Any change to
templates, pools or the seed is a new dataset version.
