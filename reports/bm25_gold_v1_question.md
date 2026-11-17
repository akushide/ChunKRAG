# Pilot retrieval evaluation (BM25) — gold_v1.json — field: question

Answerable questions: 111 of 120 (unanswerable excluded). Corpus: all documents.

## k = 3

| strategy | Hit@k | Recall@k | MRR@k | context words |
|---|---|---|---|---|
| fixed_w100_o20 | 0.928 | 0.890 | 0.838 | 300 |
| fixed_w200_o40 | 0.946 | 0.920 | 0.854 | 599 |
| fixed_w400_o80 | 0.946 | 0.920 | 0.866 | 1190 |
| heading | 0.964 | 0.931 | 0.874 | 539 |
| parent_child | 0.955 | 0.926 | 0.887 | 657 |

## k = 5

| strategy | Hit@k | Recall@k | MRR@k | context words |
|---|---|---|---|---|
| fixed_w100_o20 | 0.982 | 0.970 | 0.851 | 500 |
| fixed_w200_o40 | 0.964 | 0.959 | 0.858 | 998 |
| fixed_w400_o80 | 0.964 | 0.955 | 0.870 | 1985 |
| heading | 0.982 | 0.974 | 0.878 | 888 |
| parent_child | 0.973 | 0.962 | 0.892 | 1114 |

## k = 7

| strategy | Hit@k | Recall@k | MRR@k | context words |
|---|---|---|---|---|
| fixed_w100_o20 | 0.982 | 0.979 | 0.851 | 700 |
| fixed_w200_o40 | 0.982 | 0.982 | 0.861 | 1398 |
| fixed_w400_o80 | 0.973 | 0.968 | 0.871 | 2783 |
| heading | 0.991 | 0.986 | 0.880 | 1263 |
| parent_child | 0.991 | 0.979 | 0.895 | 1578 |

## Recall@5 by type

| strategy | جدولی | شرطی و استثنا | عددی | چندماده‌ای |
|---|---|---|---|---|
| fixed_w100_o20 | 1.00 | 1.00 | 0.97 | 0.89 |
| fixed_w200_o40 | 1.00 | 1.00 | 0.91 | 0.93 |
| fixed_w400_o80 | 1.00 | 1.00 | 0.91 | 0.91 |
| heading | 1.00 | 0.97 | 1.00 | 0.92 |
| parent_child | 1.00 | 0.94 | 1.00 | 0.90 |

## Recall@5 by difficulty

| strategy | آسان | دشوار | متوسط |
|---|---|---|---|
| fixed_w100_o20 | 0.97 | 0.90 | 1.00 |
| fixed_w200_o40 | 0.90 | 0.96 | 0.99 |
| fixed_w400_o80 | 0.90 | 0.93 | 0.99 |
| heading | 1.00 | 0.96 | 0.97 |
| parent_child | 1.00 | 0.94 | 0.95 |

## Questions missed by every strategy at k = 7

- FM-Q34 (چندماده‌ای): missing FM/F5/M54, FM/P1/M6 — مرخصی سالانه و نحوهٔ اعطای پایهٔ استحقاقی به عضو نیمه‌حضوری چگونه است؟
