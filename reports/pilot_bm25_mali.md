# Pilot retrieval evaluation (BM25) — mali_v2.json — field: question

Answerable questions: 37 of 40 (unanswerable excluded). Corpus: all documents.

## k = 3

| strategy | Hit@k | Recall@k | MRR@k | context words |
|---|---|---|---|---|
| fixed_w100_o20 | 0.973 | 0.919 | 0.946 | 300 |
| fixed_w200_o40 | 0.973 | 0.946 | 0.959 | 597 |
| fixed_w400_o80 | 0.973 | 0.932 | 0.946 | 1184 |
| heading | 1.000 | 0.950 | 0.973 | 404 |
| parent_child | 1.000 | 0.964 | 0.973 | 465 |

## k = 5

| strategy | Hit@k | Recall@k | MRR@k | context words |
|---|---|---|---|---|
| fixed_w100_o20 | 1.000 | 1.000 | 0.953 | 500 |
| fixed_w200_o40 | 1.000 | 0.986 | 0.965 | 996 |
| fixed_w400_o80 | 1.000 | 1.000 | 0.951 | 1969 |
| heading | 1.000 | 0.977 | 0.973 | 649 |
| parent_child | 1.000 | 0.977 | 0.973 | 737 |

## k = 7

| strategy | Hit@k | Recall@k | MRR@k | context words |
|---|---|---|---|---|
| fixed_w100_o20 | 1.000 | 1.000 | 0.953 | 700 |
| fixed_w200_o40 | 1.000 | 1.000 | 0.965 | 1396 |
| fixed_w400_o80 | 1.000 | 1.000 | 0.951 | 2765 |
| heading | 1.000 | 0.986 | 0.973 | 955 |
| parent_child | 1.000 | 0.986 | 0.973 | 1044 |

## Recall@5 by type

| strategy | جدولی | شرطی و استثنا | عددی | چندماده‌ای |
|---|---|---|---|---|
| fixed_w100_o20 | 1.00 | 1.00 | 1.00 | 1.00 |
| fixed_w200_o40 | 1.00 | 1.00 | 1.00 | 0.94 |
| fixed_w400_o80 | 1.00 | 1.00 | 1.00 | 1.00 |
| heading | 1.00 | 1.00 | 1.00 | 0.91 |
| parent_child | 1.00 | 1.00 | 1.00 | 0.91 |

## Recall@5 by difficulty

| strategy | آسان | دشوار | متوسط |
|---|---|---|---|
| fixed_w100_o20 | 1.00 | 1.00 | 1.00 |
| fixed_w200_o40 | 1.00 | 1.00 | 0.97 |
| fixed_w400_o80 | 1.00 | 1.00 | 1.00 |
| heading | 1.00 | 1.00 | 0.95 |
| parent_child | 1.00 | 1.00 | 0.95 |

## Questions missed by every strategy at k = 7

