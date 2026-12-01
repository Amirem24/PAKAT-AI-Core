"""Synthetic Persian SMS dataset generator (spec 02 §5.4).

Template-authored, human-labelled synthetic data: every sample's
label comes from the template it was generated from. Slot filling
(banks, amounts, names, URLs, codes) yields thousands of distinct
messages from ~120 templates across all nine §5.4 slices.

Leakage control (§5.4: split by source/sender): the split unit is
the template; afterwards any concrete sender that would cross a
split boundary pulls its smaller groups into its majority split,
and identical bodies are deduped globally. The split is therefore
clean by template, by sender and by body.

Deterministic: one seed drives everything. Output: JSONL splits +
manifest under ai-core/evaluation/datasets/2026-12-fa-v1/.
"""
import json
import os
import random
import re

SEED = 20261201
OUT_DIR = os.path.join(
    os.path.dirname(os.path.abspath(__file__)),
    "..",
    "evaluation",
    "datasets",
    "2026-12-fa-v1",
)

BANKS = ["ملت", "ملی", "تجارت", "صادرات", "رفاه", "پاسارگاد", "سامان", "پارسیان", "سپه", "آینده"]
NAMES = ["علی", "مریم", "رضا", "سارا", "محمد", "فاطمه", "حسین", "زهرا", "امیر", "نگار", "کیان", "درسا"]
ITEMS = ["گوشی", "لپ تاپ", "هدفون", "کفش رانینگ", "ساعت هوشمند", "تلویزیون", "یخچال", "ماشین لباسشویی", "دوچرخه", "عطر"]
BRANDS = ["دیجی‌کالا", "اسنپ‌شاپ", "خانومی", "تکنولایف", "بامیلو", "مدیسه", "راستین"]
CITIES = ["تهران", "مشهد", "اصفهان", "شیراز", "تبریز", "کرج", "قم", "اهواز"]
LEGIT_URLS = ["digikala.com", "snapp.ir", "bankmellat.ir", "bmi.ir", "irancell.ir", "mci.ir", "adliran.ir"]
SHORT_URLS = ["bit.ly/x7k2", "bit.ly/m3n9", "tinyurl.com/2p8x", "cutt.ly/qw31", "rb.gy/zx88", "is.gd/k99"]
FAKE_URLS = [
    "mellat-bank.xyz/login", "bmi-ir.com/verify", "bank-sepah.top/card",
    "irancell-bonus.site", "mci-charge.xyz", "adliran-refund.com",
    "sana-adl.top", "post-track.xyz/pay", "digikala-pay.site",
]
PERSON_PHONES = ["+989121234567", "+989351112233", "+989144445566", "+989017778899", "+989330001122"]
BULK_SENDERS = ["989000123456", "989000654321", "3000987654", "5000123456", "983000445566"]
SCAM_PHONES = ["+989129998877", "+989366655544", "+989053332211", "+989147770099", "+989028881199"]


def slots(rng):
    return {
        "code": str(rng.randint(1000, 999999)),
        "code4": str(rng.randint(1000, 9999)),
        "amount": f"{rng.randint(1, 900) * 10000:,}".replace(",", "٬"),
        "amount2": f"{rng.randint(1, 90) * 100000:,}".replace(",", "٬"),
        "bank": rng.choice(BANKS),
        "name": rng.choice(NAMES),
        "item": rng.choice(ITEMS),
        "brand": rng.choice(BRANDS),
        "city": rng.choice(CITIES),
        "url": rng.choice(LEGIT_URLS),
        "short": rng.choice(SHORT_URLS),
        "fake": rng.choice(FAKE_URLS),
        "percent": str(rng.choice([10, 15, 20, 25, 30, 40, 50, 60, 70])),
        "tracking": str(rng.randint(100000, 999999)),
        "phone": rng.choice(PERSON_PHONES),
        "day": str(rng.randint(1, 30)),
        "hour": str(rng.randint(8, 21)),
    }


# Each template: (category, risky, sender_pool, body)
# sender_pool entries are concrete senders; the split logic keeps a
# sender inside exactly one split.
T = []

# ---------------- PERSONAL (ham) ----------------
PERSONAL_BODIES = [
    "سلام {name}، فردا ساعت {hour} میبینمت. دیر نکنی",
    "مامان زنگ زد گفت برای شام بیا پیششون",
    "رسیدم خونه، نگران نباش",
    "عکسا رو فرستادم تو گروه، ببین",
    "میشه سر راه یه نون بگیری؟",
    "تولدت مبارک {name} جان! بهترینا برات",
    "فیلم دیشب رو دیدی؟ خیلی خوب بود",
    "کلاس فردا کنسله، استاد پیام داد",
    "من دیر میرسم، ترافیکه. شما شروع کنید",
    "شماره کارتتو بفرست پولت رو بزنم",
    "سلام خوبی؟ خیلی وقته ازت خبر ندارم",
    "بلیت قطار رو گرفتم، جمعه ساعت {hour} حرکت میکنیم",
    "یادت نره فردا جلسه داریم ساعت {hour}",
    "داداش ماشین رو بردم تعمیرگاه، تا عصر آماده میشه",
    "ممنون بابت دیروز، خیلی خوش گذشت",
    "این آدرس خونه ماست، وقتی رسیدی زنگ بزن",
]
for body in PERSONAL_BODIES:
    T.append(("PERSONAL", False, "PERSON", body))
T.append(("PERSONAL", False, "PERSON", "Hey {name}, are we still on for tomorrow at {hour}?"))
T.append(("PERSONAL", False, "PERSON", "سلام، لینک آهنگی که گفتی رو پیدا کردم: {url} بفرستم؟"))

# ---------------- BANKING / OTP (ham, protected class) ----------------
BANK_SENDERS = ["MellatBank", "BankMelli", "TejaratBank", "SaderatBank", "RefahBank", "PasargadBank", "SamanBank", "ParsianBank", "SepahBank", "AyandehBank"]
BANKING_BODIES = [
    "رمز یکبار مصرف شما {code} است. بانک {bank}",
    "بانک {bank}: کد تایید {code4} — این کد را با هیچکس به اشتراک نگذارید",
    "برداشت {amount} تومان از حساب شما. مانده: {amount2} تومان. بانک {bank}",
    "واریز {amount} تومان به حساب شما انجام شد. بانک {bank}",
    "خرید اینترنتی {amount} تومان از پایانه {tracking}. بانک {bank}",
    "مشتری گرامی بانک {bank}، رمز پویای شما {code} می‌باشد. اعتبار: ۲ دقیقه",
    "انتقال وجه {amount} تومان به کارت {tracking} ثبت شد. بانک {bank}",
    "بانک {bank}: موجودی حساب شما {amount2} تومان است",
    "پرداخت قبض {amount} تومان با موفقیت انجام شد. کد پیگیری {tracking}. بانک {bank}",
    "کد فعالسازی همراه بانک {bank}: {code4}",
    "Your one-time password is {code}. {bank} Bank. Never share it.",
    "بانک {bank}: درخواست ورود به اینترنت بانک ثبت شد. کد: {code}",
    "تسویه چک شماره {tracking} به مبلغ {amount} تومان. بانک {bank}",
    "بانک {bank}: سود سپرده {amount} تومان واریز شد",
    "هشدار امنیتی بانک {bank}: ورود جدید به حساب شما ثبت شد. اگر شما نبودید با ۰۲۱ تماس بگیرید",
    "بانک {bank}: سررسید اقساط شما {day} ماه جاری است. مبلغ {amount} تومان",
    "کد تایید تراکنش: {code} — بانک {bank} — در صورت عدم درخواست، نادیده بگیرید",
    "بانک {bank}: کارت شما به دلیل {day} تراکنش ناموفق موقتا مسدود شد. جهت رفع مسدودی به شعبه مراجعه کنید",
]
for body in BANKING_BODIES:
    T.append(("BANKING_OTP", False, "BANK", body))

# ---------------- SERVICE / TRANSACTIONAL (ham) ----------------
SERVICE_SENDERS = ["Irancell", "MCI", "TCI", "Adliran", "Post", "Snapp", "Digikala", "Tap30", "Sana", "GovService"]
SERVICE_BODIES = [
    "بسته اینترنت شما رو به اتمام است. برای تمدید کد *555# را شماره‌گیری کنید. ایرانسل",
    "قبض برق دوره جاری: {amount} ریال. شناسه پرداخت {tracking}. مهلت پرداخت تا {day} ماه",
    "مرسوله شما با کد {tracking} تحویل پیک شد. رهگیری: {url}",
    "نوبت شما در دادگاه برای تاریخ {day} ماه ساعت {hour} ثبت شد. سامانه ثنا",
    "سفارش شما در {brand} ثبت شد. کد سفارش: {tracking}",
    "راننده اسنپ شما رسید. پلاک خودرو در اپلیکیشن قابل مشاهده است",
    "کد تایید ورود به حساب کاربری شما: {code4}. دیجی‌کالا",
    "یادآوری: نوبت پزشکی شما فردا ساعت {hour} است. جهت لغو با مطب تماس بگیرید",
    "مبلغ {amount} تومان بابت شارژ سیم‌کارت کسر شد. همراه اول",
    "وضعیت درخواست شما در سامانه به «در حال بررسی» تغییر کرد. کد رهگیری {tracking}",
    "بلیت شما صادر شد. شماره بلیت {tracking}. حرکت: {day} ماه ساعت {hour}",
    "پرداخت شما به مبلغ {amount} تومان موفق بود. رسید: {tracking}",
    "آب‌بهای این دوره {amount} ریال است. پرداخت از طریق اپلیکیشن",
    "کد رهگیری مرسوله پستی شما: {tracking}. شرکت ملی پست",
    "اشتراک شما تا تاریخ {day} ماه تمدید شد. ممنون از همراهی شما",
    "هشدار: مصرف اینترنت شما به ۸۰ درصد رسید. ایرانسل",
    "نتیجه آزمایش شما آماده است. جهت مشاهده وارد سامانه شوید. کد {tracking}",
    "Your verification code is {code4}. It expires in 10 minutes.",
]
for body in SERVICE_BODIES:
    T.append(("SERVICE", False, "SERVICE", body))

# ---------------- PROMOTION — legitimate (ham risk) ----------------
PROMO_SENDERS = ["Digikala", "Snappshop", "Khanoumi", "Modiseh", "989000777111", "989000222333"]
PROMO_BODIES = [
    "جشنواره {brand}: تا {percent}٪ تخفیف روی {item}. خرید از {url} لغو11",
    "فروش ویژه آخر هفته در {brand} آغاز شد. لغو11",
    "مشتری عزیز {brand}، کد تخفیف شما: OFF{percent}. اعتبار تا پایان ماه. لغو11",
    "حراج {item} با {percent}٪ تخفیف فقط در {brand}. لغو11",
    "به مناسبت روز مادر، ارسال رایگان برای همه سفارش‌های {brand}. لغو11",
    "کالکشن جدید {brand} رسید. مشاهده در سایت {url} لغو11",
    "پیشنهاد امروز {brand}: {item} با قیمت ویژه {amount} تومان. لغو11",
    "باشگاه مشتریان {brand}: امتیاز شما به {tracking} رسید. لغو11",
    "بازگشت به مدرسه با {brand}: تخفیف تا {percent}٪ روی لوازم تحریر. لغو11",
    "فروش اقساطی {item} بدون بهره در {brand}. لغو11",
    "فقط اعضای {brand}: دسترسی زودهنگام به حراج پاییزه. لغو11",
    "هدیه تولد شما در {brand}: یک کد تخفیف {percent}٪. لغو11",
    "نظرسنجی {brand}: نظر بدهید و در قرعه‌کشی ماهانه شرکت کنید. لغو11",
    "شعبه جدید {brand} در {city} افتتاح شد. به ما سر بزنید. لغو11",
    "Weekend sale at {brand}: up to {percent}% off. To opt out send 11",
    "محصولات آرایشی {brand} با {percent}٪ تخفیف و ارسال رایگان. لغو11",
]
for body in PROMO_BODIES:
    T.append(("PROMOTION", False, "PROMO", body))

# ---------------- PROMOTION — abusive bulk (spam risk) ----------------
ABUSIVE_BODIES = [
    "تخفیف شگفت‌انگیز {percent}٪!!! فقط امروز!!! همین حالا بخر {short}",
    "پیشنهاد باورنکردنی {item} فقط {amount} تومان!! تعداد محدود!! {short}",
    "هر روز پیام میدیم تا بخری! {item} ارزان شد {short}",
    "آخرین فرصت عمرت!! {percent}٪ تخفیف واقعی نیست ولی بخر {short}",
    "خرید خرید خرید! {brand} همه چیز نصف قیمت {short}",
    "این پیام رو برای همه میفرستیم! {item} فقط امروز {short}",
    "قیمت‌ها شکست!! {item} {amount} تومان! کلیک کن {short}",
    "بدون لغو، بدون انتخاب، فقط تبلیغ! {item} رسید {short}",
    "فروشگاه ما هر ساعت تخفیف داره! {percent}٪ همین الان {short}",
    "سه روزه داریم پیام میدیم! {item} رو بخر خلاص شو {short}",
    "مگا حراج!! همه {item}ها {percent}٪ ارزان {short}",
    "تو هم برنده تخفیفی! {item} {amount} تومان {short}",
]
for body in ABUSIVE_BODIES:
    T.append(("PROMOTION", True, "BULK", body))

# ---------------- SCAM (risk) ----------------
SCAM_BODIES = [
    "تبریک! شما برنده {amount2} تومان جایزه نقدی شدید. برای دریافت عدد ۱ را ارسال کنید",
    "برنده قرعه‌کشی شدید! جهت دریافت جایزه با این شماره تماس بگیرید {phone}",
    "وام فوری {amount2} تومانی بدون ضامن و بدون سود! همین حالا پیام بده {phone}",
    "درآمد روزانه {amount} تومان از خانه! بدون سرمایه! پیام بده {short}",
    "سرمایه‌گذاری تضمینی با سود ماهانه ۴۰٪! فرصت محدود {short}",
    "ارز دیجیتال رایگان! فقط امروز ثبت‌نام کن و {amount} تومان بگیر {short}",
    "استخدام فوری با حقوق {amount2} تومان در ماه، بدون سابقه. پیام به {phone}",
    "سهام عدالت: سود شما آماده برداشت است. عدد ۲ را بفرستید",
    "یارانه شما قطع می‌شود! برای جلوگیری همین حالا اطلاعات خود را ارسال کنید {short}",
    "شما در قرعه‌کشی خودرو برنده شدید! هزینه ارسال را واریز کنید {phone}",
    "درآمد تضمینی از بازاریابی شبکه‌ای! همین امروز شروع کن {short}",
    "فروش مدرک تحصیلی معتبر بدون آزمون! تماس {phone}",
    "قرعه‌کشی بزرگ: آیفون رایگان برای ۱۰۰ نفر اول! ثبت‌نام {short}",
    "کمک هزینه معیشتی {amount} تومان برای شما واریز می‌شود. کد ملی را بفرستید {phone}",
    "سود سهام شما بلوکه شده! برای آزادسازی با ما تماس بگیرید {phone}",
    "Win {amount} cash now! Send your details to {phone} immediately",
]
for body in SCAM_BODIES:
    T.append(("SCAM", True, "SCAM_BULK", body))

# ---------------- PHISHING (risk) ----------------
PHISH_BODIES = [
    "بانک {bank}: حساب شما مسدود خواهد شد. برای رفع مسدودی وارد شوید {fake}",
    "هشدار امنیتی: ورود مشکوک به حساب شما. همین حالا تایید کنید {fake}",
    "رمز دوم کارت شما منقضی شده است. جهت تمدید کلیک کنید {fake}",
    "مرسوله شما به دلیل نقص آدرس برگشت خورد. هزینه ارسال مجدد را بپردازید {fake}",
    "ایرانسل: شارژ رایگان شما در انتظار است. فعالسازی از {fake}",
    "ابلاغیه قضایی جدید برای شما صادر شد. مشاهده ابلاغیه {fake}",
    "همراه اول: قبض شما پرداخت نشده و خط شما قطع می‌شود. پرداخت فوری {fake}",
    "دیجی‌کالا: سفارش شما لغو شد. برای استرداد وجه اطلاعات کارت را وارد کنید {fake}",
    "سامانه ثنا: پرونده جدیدی علیه شما ثبت شده است. مشاهده {fake}",
    "بانک {bank}: برای فعال‌سازی رمز پویا اطلاعات کارت را ثبت کنید {fake}",
    "Your bank account will be closed. Verify your card details now {fake}",
    "مالیات: بدهی شما ثبت شد. برای جلوگیری از جریمه پرداخت کنید {fake}",
    "کارت بانکی شما به دلیل تراکنش مشکوک قفل شد. بازکردن قفل {fake}",
    "پست: بسته شما در گمرک متوقف شده. عوارض را بپردازید {fake}",
    "تایید دو مرحله‌ای حساب شما غیرفعال می‌شود. همین حالا فعال کنید {fake}",
    "بانک {bank}: موجودی شما در خطر است. انتقال به حساب امن {fake}",
]
for body in PHISH_BODIES:
    T.append(("PHISHING", True, "SCAM_SPOOF", body))


FA_DIGITS = str.maketrans("0123456789", "۰۱۲۳۴۵۶۷۸۹")

SPLIT_NAMES = ["train", "validation", "test"]
SPLIT_RATIOS = {"train": 0.55, "validation": 0.17, "test": 0.28}

BANK_PAIRS = list(zip(BANKS, BANK_SENDERS))
SERVICE_IDS = SERVICE_SENDERS + ["RajaTicket", "BimehIran", "Metro", "WaterOrg"]
PROMO_IDS = ["Digikala", "Snappshop", "Khanoumi", "Modiseh", "Technolife", "Basalam"]
SPOOF_IDS = ["MellatBnak", "BankMeli", "IrancellIR", "AdliranIR", "SepahBnak", "TejaratBnk", "SanaAdl", "PostIR2"]


def build_pools(rng):
    """Split-local sender pools: no concrete sender exists in two
    splits, by construction (spec 02 §5.4 split-by-sender)."""
    used = set()

    def numbers(prefixes, count, width=7):
        out = []
        while len(out) < count:
            candidate = rng.choice(prefixes) + "".join(
                rng.choice("0123456789") for _ in range(width)
            )
            if candidate not in used:
                used.add(candidate)
                out.append(candidate)
        return out

    pools = {}
    for i, name in enumerate(SPLIT_NAMES):
        bank_pairs = [p for j, p in enumerate(BANK_PAIRS) if j % 3 == i]
        pools[name] = {
            "PERSON": numbers(["+98912", "+98935", "+98914", "+98901", "+98933"], 10),
            "BANK": bank_pairs,
            "SERVICE": [s for j, s in enumerate(SERVICE_IDS) if j % 3 == i],
            "PROMO": [s for j, s in enumerate(PROMO_IDS) if j % 3 == i]
            + numbers(["989000"], 3, width=6),
            "BULK": numbers(["989000", "983000", "3000", "5000"], 8, width=6),
            "SCAM": numbers(["+98912", "+98936", "+98905", "+98914", "+98902"], 8),
            "SPOOF": [s for j, s in enumerate(SPOOF_IDS) if j % 3 == i],
        }
        pools[name]["SCAM_BULK"] = pools[name]["SCAM"] + pools[name]["BULK"]
        pools[name]["SCAM_SPOOF"] = pools[name]["SCAM"] + pools[name]["SPOOF"]
    return pools


def assign_templates():
    """Stratified template assignment: within each category, templates
    go to splits in ratio order, so every split covers every slice."""
    by_category = {}
    for entry in T:
        by_category.setdefault(entry[0], []).append(entry)
    assignment = {name: [] for name in SPLIT_NAMES}
    for category, entries in by_category.items():
        sizes = {name: 0 for name in SPLIT_NAMES}
        total = sum(70 if e[1] else 45 for e in entries)
        for entry in sorted(entries, key=lambda e: -(70 if e[1] else 45)):
            size = 70 if entry[1] else 45
            best = max(
                SPLIT_NAMES,
                key=lambda n: SPLIT_RATIOS[n] * total - sizes[n],
            )
            assignment[best].append(entry)
            sizes[best] += size
    return assignment


def augment(body, rng):
    """Surface variation: digit style, small typos, punctuation."""
    if rng.random() < 0.30:
        body = body.translate(FA_DIGITS)
    if rng.random() < 0.20 and "‌" in body:
        body = body.replace("‌", " ", 1)
    if rng.random() < 0.08:
        words = body.split(" ")
        long_words = [i for i, w in enumerate(words) if len(w) >= 5]
        if long_words:
            i = rng.choice(long_words)
            w = words[i]
            j = rng.randint(1, len(w) - 1)
            words[i] = w[:j] + w[j + 1:]
            body = " ".join(words)
    if rng.random() < 0.30:
        body = body + rng.choice(["", ".", "!", " 🌹"])
    return body


def generate_split(entries, pool, rng, claimed_bodies):
    samples = []
    for category, risky, role, template in entries:
        target = 70 if risky else 45
        seen = set()
        attempts = 0
        while len(seen) < target and attempts < target * 40:
            attempts += 1
            values = slots(rng)
            if role == "BANK":
                bank_name, sender = rng.choice(pool["BANK"])
                values["bank"] = bank_name
            else:
                sender = rng.choice(pool[role])
            body = augment(template.format(**values), rng)
            if body in seen or body in claimed_bodies:
                continue
            seen.add(body)
            samples.append(
                {"body": body, "sender": sender, "category": category, "risky": risky}
            )
        claimed_bodies |= seen
    return samples


def main():
    rng = random.Random(SEED)
    pools = build_pools(rng)
    assignment = assign_templates()
    claimed = set()
    splits = {}
    for name in SPLIT_NAMES:
        splits[name] = generate_split(assignment[name], pools[name], rng, claimed)
    # Assertions: no sender and no body crosses a split boundary.
    seen_senders, seen_bodies = {}, {}
    for name, samples in splits.items():
        for sample in samples:
            assert seen_senders.setdefault(sample["sender"], name) == name, \
                f"sender leak: {sample['sender']}"
            assert seen_bodies.setdefault(sample["body"], name) == name, \
                "body leak"
    os.makedirs(OUT_DIR, exist_ok=True)
    manifest = {"version": "2026-12-fa-v1", "seed": SEED, "templates": len(T), "splits": {}}
    for name, samples in splits.items():
        random.Random(SEED + 7).shuffle(samples)
        path = os.path.join(OUT_DIR, f"{name}.jsonl")
        with open(path, "w", encoding="utf-8") as fh:
            for sample in samples:
                fh.write(json.dumps(sample, ensure_ascii=False) + "\n")
        risky = sum(1 for s in samples if s["risky"])
        by_cat = {}
        for s in samples:
            by_cat[s["category"]] = by_cat.get(s["category"], 0) + 1
        manifest["splits"][name] = {
            "total": len(samples), "risky": risky, "byCategory": by_cat,
        }
        print(name, "total", len(samples), "risky", risky, by_cat)
    with open(os.path.join(OUT_DIR, "manifest.json"), "w", encoding="utf-8") as fh:
        json.dump(manifest, fh, ensure_ascii=False, indent=1)
    print("templates:", len(T))


if __name__ == "__main__":
    main()
