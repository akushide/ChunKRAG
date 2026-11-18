# Retrieval evaluation (hybrid) — gold_v1.json — field: question

Answerable questions: 111 of 120 (unanswerable excluded). Corpus: all documents.

## k = 3

| strategy | Hit@k | Recall@k | MRR@k | context words |
|---|---|---|---|---|
| fixed_w100_o20 | 0.946 | 0.904 | 0.860 | 300 |
| fixed_w200_o40 | 0.946 | 0.920 | 0.829 | 600 |
| fixed_w400_o80 | 0.928 | 0.898 | 0.832 | 1197 |
| heading | 0.964 | 0.929 | 0.922 | 525 |
| parent_child | 0.991 | 0.952 | 0.926 | 644 |

## k = 5

| strategy | Hit@k | Recall@k | MRR@k | context words |
|---|---|---|---|---|
| fixed_w100_o20 | 0.964 | 0.938 | 0.864 | 500 |
| fixed_w200_o40 | 0.982 | 0.959 | 0.836 | 999 |
| fixed_w400_o80 | 0.973 | 0.956 | 0.843 | 1993 |
| heading | 0.991 | 0.973 | 0.929 | 858 |
| parent_child | 0.991 | 0.973 | 0.926 | 1095 |

## k = 7

| strategy | Hit@k | Recall@k | MRR@k | context words |
|---|---|---|---|---|
| fixed_w100_o20 | 0.982 | 0.964 | 0.867 | 700 |
| fixed_w200_o40 | 0.982 | 0.968 | 0.836 | 1399 |
| fixed_w400_o80 | 1.000 | 0.982 | 0.847 | 2792 |
| heading | 1.000 | 0.986 | 0.930 | 1210 |
| parent_child | 1.000 | 0.986 | 0.928 | 1563 |

## Recall@5 by type

| strategy | جدولی | شرطی و استثنا | عددی | چندماده‌ای |
|---|---|---|---|---|
| fixed_w100_o20 | 1.00 | 0.97 | 0.94 | 0.83 |
| fixed_w200_o40 | 1.00 | 1.00 | 0.97 | 0.84 |
| fixed_w400_o80 | 1.00 | 1.00 | 0.94 | 0.87 |
| heading | 1.00 | 0.97 | 1.00 | 0.91 |
| parent_child | 1.00 | 0.97 | 1.00 | 0.91 |

## Recall@5 by difficulty

| strategy | آسان | دشوار | متوسط |
|---|---|---|---|
| fixed_w100_o20 | 0.97 | 0.79 | 0.98 |
| fixed_w200_o40 | 1.00 | 0.85 | 0.98 |
| fixed_w400_o80 | 0.94 | 0.88 | 1.00 |
| heading | 1.00 | 0.89 | 0.99 |
| parent_child | 1.00 | 0.93 | 0.97 |

## Questions missed by every strategy at k = 7

- FM-Q31 (چندماده‌ای): missing Nesab1405/X0/M1 — مبلغ کمک‌هزینهٔ ازدواج فرزند عضو در سال ۱۴۰۵ چقدر است؟
- NoFM-Q31 (چندماده‌ای): missing Nesab1405/X0/M1 — مبلغ کمک‌هزینهٔ فوت همسر عضو غیرهیئت‌علمی در سال ۱۴۰۵ چقدر است؟
