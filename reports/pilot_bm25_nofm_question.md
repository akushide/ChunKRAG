# Pilot retrieval evaluation (BM25) — nofm_v1.json — field: question

Answerable questions: 37 of 40 (unanswerable excluded). Corpus: all documents.

## k = 3

| strategy | Hit@k | Recall@k | MRR@k | context words |
|---|---|---|---|---|
| fixed_w100_o20 | 0.919 | 0.874 | 0.766 | 300 |
| fixed_w200_o40 | 0.946 | 0.923 | 0.806 | 599 |
| fixed_w400_o80 | 0.946 | 0.910 | 0.865 | 1194 |
| heading | 0.946 | 0.910 | 0.833 | 643 |
| parent_child | 0.946 | 0.910 | 0.847 | 789 |

## k = 5

| strategy | Hit@k | Recall@k | MRR@k | context words |
|---|---|---|---|---|
| fixed_w100_o20 | 1.000 | 0.977 | 0.785 | 500 |
| fixed_w200_o40 | 0.973 | 0.973 | 0.813 | 999 |
| fixed_w400_o80 | 0.973 | 0.946 | 0.870 | 1994 |
| heading | 1.000 | 1.000 | 0.847 | 1050 |
| parent_child | 0.973 | 0.964 | 0.854 | 1303 |

## k = 7

| strategy | Hit@k | Recall@k | MRR@k | context words |
|---|---|---|---|---|
| fixed_w100_o20 | 1.000 | 0.991 | 0.785 | 700 |
| fixed_w200_o40 | 1.000 | 1.000 | 0.818 | 1399 |
| fixed_w400_o80 | 1.000 | 0.986 | 0.874 | 2794 |
| heading | 1.000 | 1.000 | 0.847 | 1449 |
| parent_child | 0.973 | 0.964 | 0.854 | 1868 |

## Recall@5 by type

| strategy | جدولی | شرطی و استثنا | عددی | چندماده‌ای |
|---|---|---|---|---|
| fixed_w100_o20 | 1.00 | 1.00 | 1.00 | 0.90 |
| fixed_w200_o40 | 1.00 | 1.00 | 0.92 | 1.00 |
| fixed_w400_o80 | 1.00 | 1.00 | 0.92 | 0.88 |
| heading | 1.00 | 1.00 | 1.00 | 1.00 |
| parent_child | 1.00 | 0.89 | 1.00 | 0.96 |

## Recall@5 by difficulty

| strategy | آسان | دشوار | متوسط |
|---|---|---|---|
| fixed_w100_o20 | 1.00 | 0.92 | 1.00 |
| fixed_w200_o40 | 0.88 | 1.00 | 1.00 |
| fixed_w400_o80 | 0.88 | 0.95 | 0.97 |
| heading | 1.00 | 1.00 | 1.00 |
| parent_child | 1.00 | 0.97 | 0.95 |

## Questions missed by every strategy at k = 7

