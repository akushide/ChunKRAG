"""gold_v1 -> gold_v2: two reviewer-approved corrections (2026-11-19).

Mali-Q01  question_user reworded: the v1 paraphrase («دفتر حساب‌ها ... باز/بسته») led the fixed-window
          runs to abstain; the new wording keeps the user register and is unambiguous.
Mali-Q38  relabelled from «بی‌پاسخ در متن» to a cross-document question: the financial bylaw sets no
          rate, but article 62 of the faculty bylaw (FM/F6/M62) does, and every generated answer found
          it. question_user is unchanged, so no Q38 answer has to be regenerated.

    python tools/make_gold_v2.py      # writes gold/gold_v2.json and gold/gold_v2.csv
"""
import csv
import json
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

CHANGES = {
    "Mali-Q01": {
        "question_user": "دورهٔ یک‌سالهٔ حساب‌های دانشگاه از چه روزی شروع می‌شود و کی تمام می‌شود؟",
        "review_note": "v2: بازنویسی پرسش کاربری (پرسش v1 مبهم بود).",
    },
    "Mali-Q38": {
        "question": "حق‌التدریس یک ساعت تدریس اعضای هیأت علمی چگونه تعیین می‌شود و آیا دانشگاه می‌تواند "
                    "از محل درآمدهای اختصاصی بیش از آن بپردازد؟",
        "answer": "آیین‌نامهٔ مالی نرخی تعیین نکرده است. طبق مادهٔ ۶۲ آیین‌نامهٔ استخدامی اعضای هیئت علمی، "
                  "حق‌التدریس یک ساعت تدریس نظری (و یک‌ونیم ساعت تدریس عملی) بر اساس یک‌چهلم مجموع حقوق "
                  "مرتبه، پایه و فوق‌العادهٔ شغل (مخصوص) عضو تعیین می‌شود و در تحصیلات تکمیلی حداکثر با ضریب "
                  "یک‌ونیم محاسبه می‌شود. پیوست ۱ آیین‌نامهٔ مالی (مادهٔ ۵) اجازه می‌دهد از محل درآمد اختصاصی "
                  "حداکثر ۵۰ درصد و در موارد استثنایی تا ۱۰۰ درصد بیش از مبالغ مقرر پرداخت شود.",
        "refs": ["FM/F6/M62", "Mali/P1/M5"],
        "type": "چندماده‌ای",
        "review_note": "v2: در v1 «بی‌پاسخ در متن» بود؛ پاسخ در مادهٔ ۶۲ آیین‌نامهٔ هیئت علمی آمده است. "
                       "چندسندی: آیین‌نامهٔ مالی + آیین‌نامهٔ هیئت علمی. هم‌پوشانی جزئی با FM-Q16.",
    },
}


def main():
    gold = json.load(open(os.path.join(ROOT, "gold", "gold_v1.json"), encoding="utf-8"))
    seen = set()
    for q in gold:
        if q["id"] in CHANGES:
            q.update(CHANGES[q["id"]])
            seen.add(q["id"])
    assert seen == set(CHANGES), seen
    with open(os.path.join(ROOT, "gold", "gold_v2.json"), "w", encoding="utf-8") as f:
        json.dump(gold, f, ensure_ascii=False, indent=1)
    cols = ["id", "bylaw", "question", "question_user", "answer", "refs", "type", "difficulty"]
    with open(os.path.join(ROOT, "gold", "gold_v2.csv"), "w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(cols)
        for q in gold:
            w.writerow(["; ".join(q[c]) if c == "refs" else q[c] for c in cols])
    print(f"gold_v2: {len(gold)} questions, changed {sorted(seen)}")


if __name__ == "__main__":
    main()
