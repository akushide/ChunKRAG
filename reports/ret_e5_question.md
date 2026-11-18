# Retrieval evaluation (e5) — gold_v1.json — field: question

Answerable questions: 111 of 120 (unanswerable excluded). Corpus: all documents.

## k = 3

| strategy | Hit@k | Recall@k | MRR@k | context words |
|---|---|---|---|---|
| fixed_w100_o20 | 0.919 | 0.868 | 0.773 | 300 |
| fixed_w200_o40 | 0.892 | 0.857 | 0.776 | 599 |
| fixed_w400_o80 | 0.892 | 0.857 | 0.758 | 1191 |
| heading | 0.973 | 0.926 | 0.898 | 504 |
| parent_child | 0.991 | 0.940 | 0.901 | 627 |

## k = 5

| strategy | Hit@k | Recall@k | MRR@k | context words |
|---|---|---|---|---|
| fixed_w100_o20 | 0.946 | 0.910 | 0.780 | 500 |
| fixed_w200_o40 | 0.955 | 0.920 | 0.790 | 999 |
| fixed_w400_o80 | 0.919 | 0.893 | 0.765 | 1988 |
| heading | 0.991 | 0.973 | 0.902 | 823 |
| parent_child | 1.000 | 0.977 | 0.903 | 1078 |

## k = 7

| strategy | Hit@k | Recall@k | MRR@k | context words |
|---|---|---|---|---|
| fixed_w100_o20 | 0.973 | 0.932 | 0.784 | 700 |
| fixed_w200_o40 | 0.973 | 0.946 | 0.793 | 1398 |
| fixed_w400_o80 | 0.946 | 0.920 | 0.770 | 2781 |
| heading | 0.991 | 0.977 | 0.902 | 1151 |
| parent_child | 1.000 | 0.982 | 0.903 | 1526 |

## Recall@5 by type

| strategy | جدولی | شرطی و استثنا | عددی | چندماده‌ای |
|---|---|---|---|---|
| fixed_w100_o20 | 1.00 | 0.94 | 0.91 | 0.77 |
| fixed_w200_o40 | 1.00 | 0.94 | 0.94 | 0.78 |
| fixed_w400_o80 | 0.95 | 0.91 | 0.88 | 0.83 |
| heading | 1.00 | 0.97 | 1.00 | 0.91 |
| parent_child | 1.00 | 1.00 | 1.00 | 0.89 |

## Recall@5 by difficulty

| strategy | آسان | دشوار | متوسط |
|---|---|---|---|
| fixed_w100_o20 | 0.94 | 0.76 | 0.96 |
| fixed_w200_o40 | 1.00 | 0.77 | 0.94 |
| fixed_w400_o80 | 0.97 | 0.72 | 0.92 |
| heading | 1.00 | 0.91 | 0.98 |
| parent_child | 1.00 | 0.96 | 0.97 |

## Questions missed by every strategy at k = 7

- FM-Q31 (چندماده‌ای): missing Nesab1405/X0/M1 — مبلغ کمک‌هزینهٔ ازدواج فرزند عضو در سال ۱۴۰۵ چقدر است؟
- NoFM-Q31 (چندماده‌ای): missing Nesab1405/X0/M1 — مبلغ کمک‌هزینهٔ فوت همسر عضو غیرهیئت‌علمی در سال ۱۴۰۵ چقدر است؟
