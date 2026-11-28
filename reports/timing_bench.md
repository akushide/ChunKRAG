# Controlled timing benchmark (k = 5)

100 calls, 100 clean (no rate-limit switch, no retry, single generation call). Median and interquartile range; server times are Groq's own timings (no network or queueing).

| Strategy | n | Prompt tokens | Completion tokens | Wall time (s) | Groq total (s) | Prompt time (s) | Completion time (s) |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Fixed-100 | 20 | 1334 (1316-1363) | 430 (314-571) | 2.0 (1.7-2.8) | 0.96 (0.74-1.26) | 0.060 (0.055-0.065) | 0.90 (0.67-1.21) |
| Fixed-200 | 20 | 2281 (2168-2349) | 444 (323-555) | 2.1 (1.8-3.0) | 1.11 (0.77-1.28) | 0.104 (0.097-0.111) | 0.92 (0.67-1.17) |
| Fixed-400 | 20 | 3985 (3815-4113) | 432 (303-530) | 2.4 (1.6-3.2) | 1.06 (0.84-1.35) | 0.192 (0.173-0.212) | 0.90 (0.63-1.10) |
| Heading | 20 | 1692 (1407-2279) | 392 (234-609) | 2.1 (1.7-3.8) | 0.93 (0.57-1.50) | 0.094 (0.064-0.110) | 0.85 (0.49-1.43) |
| Parent-child | 20 | 2135 (1527-3134) | 425 (279-574) | 2.7 (1.9-3.5) | 1.08 (0.74-1.42) | 0.135 (0.098-0.188) | 0.92 (0.58-1.21) |

Paired difference in wall time, parent-child minus each strategy (median over questions, seconds):

- vs Fixed-100: +0.9 s (n = 20)
- vs Fixed-200: +0.2 s (n = 20)
- vs Fixed-400: +0.2 s (n = 20)
- vs Heading: +0.5 s (n = 20)
