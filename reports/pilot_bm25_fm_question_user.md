# Pilot retrieval evaluation (BM25) — fm_v1.json — field: question_user

Answerable questions: 37 of 40 (unanswerable excluded). Corpus: all documents.

## k = 3

| strategy | Hit@k | Recall@k | MRR@k | context words |
|---|---|---|---|---|
| fixed_w100_o20 | 0.730 | 0.716 | 0.545 | 300 |
| fixed_w200_o40 | 0.676 | 0.662 | 0.568 | 600 |
| fixed_w400_o80 | 0.784 | 0.757 | 0.590 | 1195 |
| heading | 0.703 | 0.662 | 0.563 | 595 |
| parent_child | 0.703 | 0.662 | 0.572 | 812 |

## k = 5

| strategy | Hit@k | Recall@k | MRR@k | context words |
|---|---|---|---|---|
| fixed_w100_o20 | 0.757 | 0.757 | 0.552 | 500 |
| fixed_w200_o40 | 0.757 | 0.743 | 0.586 | 999 |
| fixed_w400_o80 | 0.784 | 0.770 | 0.590 | 1983 |
| heading | 0.784 | 0.757 | 0.582 | 1005 |
| parent_child | 0.703 | 0.676 | 0.572 | 1408 |

## k = 7

| strategy | Hit@k | Recall@k | MRR@k | context words |
|---|---|---|---|---|
| fixed_w100_o20 | 0.757 | 0.757 | 0.552 | 700 |
| fixed_w200_o40 | 0.784 | 0.770 | 0.591 | 1397 |
| fixed_w400_o80 | 0.838 | 0.824 | 0.598 | 2783 |
| heading | 0.811 | 0.797 | 0.586 | 1461 |
| parent_child | 0.757 | 0.743 | 0.580 | 2056 |

## Recall@5 by type

| strategy | جدولی | شرطی و استثنا | عددی | چندماده‌ای |
|---|---|---|---|---|
| fixed_w100_o20 | 1.00 | 0.55 | 0.82 | 0.60 |
| fixed_w200_o40 | 1.00 | 0.55 | 0.73 | 0.70 |
| fixed_w400_o80 | 1.00 | 0.55 | 0.82 | 0.70 |
| heading | 1.00 | 0.55 | 0.82 | 0.60 |
| parent_child | 1.00 | 0.45 | 0.64 | 0.60 |

## Recall@5 by difficulty

| strategy | آسان | دشوار | متوسط |
|---|---|---|---|
| fixed_w100_o20 | 0.88 | 0.57 | 0.77 |
| fixed_w200_o40 | 0.75 | 0.64 | 0.77 |
| fixed_w400_o80 | 1.00 | 0.64 | 0.73 |
| heading | 0.88 | 0.57 | 0.77 |
| parent_child | 0.75 | 0.57 | 0.68 |

## Questions missed by every strategy at k = 7

- FM-Q15 (عددی): missing FM/F9/M96 — استاد تمام تا چند سالگی می‌تواند کار کند؟
- FM-Q20 (شرطی و استثنا): missing FM/F3/M12 — قراردادی (پیمانی) هستم؛ کی و با چه شرایطی رسمی می‌شوم؟
- FM-Q21 (شرطی و استثنا): missing FM/F3/M13 — دورهٔ پیمانی‌ام تمام شده و امتیاز لازم را ندارم؛ اخراجم می‌کنند؟
- FM-Q25 (چندماده‌ای): missing FM/F10/M109, FM/F4/M45 — اگر سه سال پشت سر هم امتیاز ترفیع نیاورم، چه می‌شود؟
- FM-Q29 (شرطی و استثنا): missing FM/F10/M115 — مدیر گروه هستم؛ می‌توانم هم‌زمان معاون دانشکده هم بشوم؟
- FM-Q34 (چندماده‌ای): missing FM/F5/M54 — در حالت نیمه‌حضوری، مرخصی سالانه و پایهٔ ترفیعم چه تغییری می‌کند؟
