# Stage 1 summary — retrieval (120 gold questions, 111 answerable; whole 4-document corpus)

Embeddings: multilingual-e5-large on CPU, "passage:"/"query:" prefixes, exact cosine.
Hybrid = reciprocal-rank fusion (k=60) of BM25 and E5. Numbers: Recall@k / MRR@k / context words.

## User-language questions (the realistic setting), k = 5

| strategy | BM25 | E5 | Hybrid |
|---|---|---|---|
| fixed 100/20 | .706 / .509 / 500 | .853 / .719 / 500 | .836 / .684 / 500 |
| fixed 200/40 | .715 / .564 / 999 | .878 / .696 / 999 | .875 / .732 / 998 |
| fixed 400/80 | .698 / .578 / 1987 | .869 / .684 / 1994 | .860 / .727 / 1993 |
| heading | .688 / .544 / 939 | .863 / .784 / 781 | .848 / .723 / 865 |
| parent-child | .691 / .524 / 1296 | **.893 / .801** / 1066 | .856 / .732 / 1113 |

## Findings
1. Lexical gap: with bylaw wording every method is near ceiling (BM25 R@5 .955-.974); with user
   wording BM25 drops to ~.70. Dense E5 recovers most of it (R@5 .85-.89).
2. Retriever x chunking interaction: under BM25 the best unit is the large fixed window (k=3);
   under E5 the structure-aware units (heading, parent-child) rank the gold article clearly
   higher at about half the context of fixed-400.
   Paired bootstrap (5000 resamples, E5, user wording, MRR@5):
   parent-child - fixed-200 = +0.104 [+0.041, +0.167]; heading - fixed-200 = +0.087 [+0.012, +0.161];
   parent-child - fixed-400 = +0.117 [+0.044, +0.187]; parent-child - heading = +0.017 [-0.041, +0.077].
3. Hybrid fusion does not help E5 here (it lowers MRR for structure-aware chunks): BM25 adds
   mostly noise when the query vocabulary differs from the bylaw vocabulary.
4. Cross-document questions (FM-Q31, NoFM-Q31: allowance = 20% of the annual cabinet threshold)
   are missed by every method even with bylaw wording: the query never mentions the threshold,
   the link is inside the article text. Single-shot retrieval cannot follow it (multi-hop needed).
5. Multi-article questions are the hardest type (E5 R@5 .62-.75); table questions are solved (.95-1.0).

## Decision for stage 2
Generate answers from the E5 retrieval of the user-language questions
(out/retrieval/e5_question_user.jsonl): 5 strategies x k in {3,5,7} x 120 questions = 1800 cases.
