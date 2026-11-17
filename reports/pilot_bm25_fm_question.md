# Pilot retrieval evaluation (BM25) — fm_v1.json — field: question

Answerable questions: 37 of 40 (unanswerable excluded). Corpus: all documents.

## k = 3

| strategy | Hit@k | Recall@k | MRR@k | context words |
|---|---|---|---|---|
| fixed_w100_o20 | 0.892 | 0.878 | 0.802 | 300 |
| fixed_w200_o40 | 0.919 | 0.892 | 0.797 | 600 |
| fixed_w400_o80 | 0.919 | 0.919 | 0.788 | 1191 |
| heading | 0.946 | 0.932 | 0.815 | 570 |
| parent_child | 0.919 | 0.905 | 0.842 | 718 |

## k = 5

| strategy | Hit@k | Recall@k | MRR@k | context words |
|---|---|---|---|---|
| fixed_w100_o20 | 0.946 | 0.932 | 0.815 | 500 |
| fixed_w200_o40 | 0.919 | 0.919 | 0.797 | 999 |
| fixed_w400_o80 | 0.919 | 0.919 | 0.788 | 1991 |
| heading | 0.946 | 0.946 | 0.815 | 965 |
| parent_child | 0.946 | 0.946 | 0.849 | 1301 |

## k = 7

| strategy | Hit@k | Recall@k | MRR@k | context words |
|---|---|---|---|---|
| fixed_w100_o20 | 0.946 | 0.946 | 0.815 | 700 |
| fixed_w200_o40 | 0.946 | 0.946 | 0.802 | 1399 |
| fixed_w400_o80 | 0.919 | 0.919 | 0.788 | 2791 |
| heading | 0.973 | 0.973 | 0.819 | 1385 |
| parent_child | 1.000 | 0.986 | 0.858 | 1821 |

## Recall@5 by type

| strategy | جدولی | شرطی و استثنا | عددی | چندماده‌ای |
|---|---|---|---|---|
| fixed_w100_o20 | 1.00 | 1.00 | 0.91 | 0.70 |
| fixed_w200_o40 | 1.00 | 1.00 | 0.82 | 0.80 |
| fixed_w400_o80 | 1.00 | 1.00 | 0.82 | 0.80 |
| heading | 1.00 | 0.91 | 1.00 | 0.80 |
| parent_child | 1.00 | 0.91 | 1.00 | 0.80 |

## Recall@5 by difficulty

| strategy | آسان | دشوار | متوسط |
|---|---|---|---|
| fixed_w100_o20 | 0.88 | 0.79 | 1.00 |
| fixed_w200_o40 | 0.75 | 0.86 | 1.00 |
| fixed_w400_o80 | 0.75 | 0.86 | 1.00 |
| heading | 1.00 | 0.86 | 0.95 |
| parent_child | 1.00 | 0.86 | 0.95 |

## Questions missed by every strategy at k = 7

- FM-Q34 (چندماده‌ای): missing FM/F5/M54, FM/P1/M6 — مرخصی سالانه و نحوهٔ اعطای پایهٔ استحقاقی به عضو نیمه‌حضوری چگونه است؟
