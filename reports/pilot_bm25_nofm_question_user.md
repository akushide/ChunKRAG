# Pilot retrieval evaluation (BM25) — nofm_v1.json — field: question_user

Answerable questions: 37 of 40 (unanswerable excluded). Corpus: all documents.

## k = 3

| strategy | Hit@k | Recall@k | MRR@k | context words |
|---|---|---|---|---|
| fixed_w100_o20 | 0.595 | 0.541 | 0.500 | 300 |
| fixed_w200_o40 | 0.676 | 0.635 | 0.563 | 600 |
| fixed_w400_o80 | 0.649 | 0.599 | 0.568 | 1200 |
| heading | 0.676 | 0.635 | 0.545 | 560 |
| parent_child | 0.703 | 0.631 | 0.527 | 775 |

## k = 5

| strategy | Hit@k | Recall@k | MRR@k | context words |
|---|---|---|---|---|
| fixed_w100_o20 | 0.730 | 0.685 | 0.532 | 500 |
| fixed_w200_o40 | 0.784 | 0.739 | 0.589 | 1000 |
| fixed_w400_o80 | 0.703 | 0.676 | 0.580 | 1997 |
| heading | 0.730 | 0.689 | 0.557 | 946 |
| parent_child | 0.811 | 0.752 | 0.553 | 1270 |

## k = 7

| strategy | Hit@k | Recall@k | MRR@k | context words |
|---|---|---|---|---|
| fixed_w100_o20 | 0.757 | 0.712 | 0.537 | 700 |
| fixed_w200_o40 | 0.811 | 0.797 | 0.593 | 1399 |
| fixed_w400_o80 | 0.811 | 0.770 | 0.596 | 2791 |
| heading | 0.757 | 0.743 | 0.562 | 1368 |
| parent_child | 0.838 | 0.793 | 0.557 | 1757 |

## Recall@5 by type

| strategy | جدولی | شرطی و استثنا | عددی | چندماده‌ای |
|---|---|---|---|---|
| fixed_w100_o20 | 0.75 | 0.33 | 0.92 | 0.67 |
| fixed_w200_o40 | 0.88 | 0.44 | 0.92 | 0.67 |
| fixed_w400_o80 | 0.75 | 0.33 | 0.92 | 0.62 |
| heading | 0.88 | 0.44 | 0.92 | 0.44 |
| parent_child | 0.88 | 0.44 | 1.00 | 0.60 |

## Recall@5 by difficulty

| strategy | آسان | دشوار | متوسط |
|---|---|---|---|
| fixed_w100_o20 | 0.75 | 0.53 | 0.74 |
| fixed_w200_o40 | 0.75 | 0.68 | 0.76 |
| fixed_w400_o80 | 0.75 | 0.55 | 0.71 |
| heading | 0.75 | 0.60 | 0.71 |
| parent_child | 0.88 | 0.68 | 0.74 |

## Questions missed by every strategy at k = 7

- NoFM-Q10 (چندماده‌ای): missing NoFM/P10/M3, NoFM/P10/M4 — رئیس ادارهٔ مالی هستم؛ فوق‌العادهٔ فنی‌ام چقدر است و تا کجا می‌تواند بالا برود؟
- NoFM-Q11 (جدولی): missing NoFM/P14/M3 — نمرهٔ ارزیابی سالانهٔ کارمندان از چند است و چطور تقسیم می‌شود؟
- NoFM-Q20 (شرطی و استثنا): missing NoFM/F2/M11 — دورهٔ آزمایشی‌ام تمام شده و تأیید نشدم؛ اخراج می‌شوم؟
- NoFM-Q21 (شرطی و استثنا): missing NoFM/F2/M4 — ۳۷ سالم است، متأهلم، دو بچه دارم و لیسانس دارم؛ می‌توانم استخدام شوم؟
- NoFM-Q22 (شرطی و استثنا): missing NoFM/F5/M38 — بچهٔ چهار ساله دارم؛ چقدر از ساعت کارم کم می‌شود؟
- NoFM-Q23 (شرطی و استثنا): missing NoFM/F5/M38 — پدر تنهایی هستم با بچهٔ پنج ساله؛ کاهش ساعت کار دارم؟
- NoFM-Q36 (چندماده‌ای): missing FM/F8/M81 — مرخصی سالانهٔ استادها با کارمندان چه فرقی دارد؟
