"""Generates feature-golden.json — shared golden vectors that pin the
Kotlin and Python feature extractors to identical output.

Run: python3 make_golden.py  (writes ../evaluation/feature-golden.json)
The same file is copied into the app repo's domain test resources.
"""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from features import extract  # noqa: E402

SAMPLES = [
    ("رمز یکبار مصرف شما 123456 است. بانک ملت", "MellatBank"),
    ("تخفیف ۵۰ درصدی فقط امروز! برای خرید به bit.ly/x7 مراجعه کنید لغو11", "989000123456"),
    ("Your account has been suspended. Verify now at https://bit.ly/abc123 to avoid closure", "+15551234567"),
    ("سلام، فردا ساعت ۵ میبینمت. ناهار مهمون من", "+989121234567"),
    ("قبض برق شما به مبلغ ۲۵۰۰۰۰ ریال صادر شد. شناسه پرداخت: 987654321", "Qadr"),
    ("برنده شدید! برای دریافت جایزه ۱۰۰ میلیون تومانی عدد ۱ را به 3000xxxx ارسال کنید", "3000123456"),
    ("Dear customer, your OTP is 8841. Do not share this code with anyone.", "MyBank"),
    ("سفارش شما با کد پیگیری 445566 ثبت شد و در حال آماده سازی است", "Digikala"),
    ("a", "12345"),
    ("واریز ۵,۰۰۰,۰۰۰ تومان به حساب شما انجام شد. مانده: ۱۲,۳۰۰,۰۰۰ تومان", "989891234567"),
]


def main():
    out = []
    for body, sender in SAMPLES:
        features = extract(body, sender)
        out.append(
            {
                "body": body,
                "sender": sender,
                "features": {
                    str(idx): round(value, 6)
                    for idx, value in sorted(features.items())
                },
            }
        )
    target = os.path.join(
        os.path.dirname(os.path.abspath(__file__)),
        "..",
        "evaluation",
        "feature-golden.json",
    )
    with open(target, "w", encoding="utf-8") as fh:
        json.dump(out, fh, ensure_ascii=False, indent=1)
    print("wrote", target, "samples:", len(out))


if __name__ == "__main__":
    main()
