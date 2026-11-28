# ChunKRAG

بررسی اثر روش چانکینگ بر بازیابی و پاسخ‌گویی روی آیین‌نامه‌های دانشگاه ملی مهارت
(استخدامی هیئت علمی، استخدامی غیر هیئت علمی، مالی و معاملاتی).

## وضعیت

| مرحله | وضعیت |
|---|---|
| ۱. ممیزی ساختاری فایل‌های md | انجام شد (`out/audit.md`) |
| ۲. سه روش چانکینگ | انجام شد (`out/chunks/`) |
| ۳. مجموعه پرسش و پاسخ مرجع | انجام نشده |
| ۴. بازیابی با k=3,5,7 و معیارها | انجام نشده |
| ۵. تولید پاسخ و ارزیابی آن | انجام نشده |

## اجرا

فقط به پایتون ۳.۹+ نیاز دارد (بدون وابستگی خارجی).

```bash
PYTHONPATH=src python -m chunkrag.build --data data --out out
python -m unittest discover -s tests
```

فایل‌های ورودی در `data/` با همین نام‌ها: `TVU_FM.md`، `TVU_No_FM.md`، `TVU_MaliEdari.md`
(ثبت در `src/chunkrag/config.py`).

## روش‌های چانکینگ (اندازه‌ها بر حسب کلمه)

| نام | توضیح | پیکربندی پیش‌فرض |
|---|---|---|
| `fixed` | پنجرهٔ لغزان N کلمه‌ای با هم‌پوشانی روی متن تخت‌شده؛ از ساختار خبر ندارد | 100/20، 200/40، 400/80 |
| `heading` | هر ماده یک چانک؛ مادهٔ بلند در مرز تبصره/بند شکسته می‌شود | حداکثر 350 |
| `parent_child` | فرزندهای کوچک ایندکس می‌شوند، والد (کل ماده) به مدل داده می‌شود | والد 600، فرزند 90 با هم‌پوشانی 20 |

هر چانک فهرست ماده‌هایی را که پوشش می‌دهد در `refs` دارد (شناسه‌هایی مثل `FM/F4/M21` یا
`NoFM/P3/M2`). پس یک مجموعهٔ مرجع «پرسش ← شناسهٔ ماده» همهٔ روش‌ها را با یک معیار می‌سنجد.

## خروجی‌ها

- `out/audit.md` — یافته‌های ممیزی (باید در خود md اصلاح شوند)
- `out/articles.jsonl` — پیکرهٔ ساخت‌یافته، هر ماده یک رکورد
- `out/chunks/*.jsonl` — چانک‌های هر روش
- `out/chunk_stats.md` — آمار اندازهٔ چانک‌ها

## تصمیم‌های طراحی

- نیم‌فاصله حفظ می‌شود؛ ارقام به ASCII تبدیل می‌شوند؛ «ي/ك/ۀ» یکسان‌سازی می‌شود.
- غلط‌های تبدیل با فرهنگ جایگزینی در کد وصله نمی‌شوند؛ ممیزی گزارش می‌دهد و منبع اصلاح می‌شود.
- جدول‌های JSON به ردیف‌های خودتوضیح «ستون: مقدار» تبدیل می‌شوند و هیچ ردیفی وسط چانک بریده نمی‌شود.
- فهرست مطالب محتوای قابل بازیابی نیست و حذف می‌شود.

## Retrieval evaluation with E5 (stage 1)

Same embedding model as the M19 platform
([M19-RAG-Judge-Benchmark](https://github.com/akushide/M19-RAG-Judge-Benchmark), commit `8090931`),
used read-only: nothing is added to that repository.

```bash
pip install -r requirements-rag.txt
# 1) embed all chunk sets + the 240 questions (CPU: roughly 20-40 min, resumable)
PYTHONPATH=src python -m chunkrag.embed --model "C:/models/multilingual-e5-large" --out out/emb
# 2) evaluate bm25 / e5 / hybrid for both question wordings, k = 3, 5, 7
for r in bm25 e5 hybrid; do for f in question question_user; do
  PYTHONPATH=src python -m chunkrag.retrieval_eval --gold gold/gold_v2.json --retriever $r --field $f \
      --out reports/ret_${r}_${f}_v2 --dump out/retrieval/${r}_${f}_v2.jsonl
done; done
```
On Windows (cmd) use `set PYTHONPATH=src` once and run the same `python -m ...` lines.
Chunks are embedded with the prefix `passage: ` and questions with `query: ` (E5 convention).
Search is exact cosine over normalised vectors (no vector database needed at this size).
`out/retrieval/*.jsonl` holds the top-7 chunks per question and strategy; the answer-generation
stage reads it, so every strategy, k and wording is answered from a fixed, logged context.

## Answer generation and judging (stages 2-3)

Generation and judging reuse the M19 code **read-only** from a local clone
(`git clone https://github.com/akushide/M19-RAG-Judge-Benchmark`, commit `8090931`); point
`M19_DIR` at it. Nothing is written to that repository.

```bash
set M19_DIR=C:/path/M19-RAG-Judge-Benchmark            # Windows; export ... on Linux/macOS
copy Keys.env.example Keys.env                          # add one or more Groq keys
python -m chunkrag.generate --show-prompt               # inspect the adapted v24 prompt
python -m chunkrag.generate --retrieval out/retrieval/e5_question_user.jsonl \
    --out out/answers/e5_question_user.csv --limit 5    # trial; drop --limit for the full run
python -m chunkrag.judge prepare --answers out/answers/e5_question_user.csv \
    --retrieval out/retrieval/e5_question_user.jsonl out/retrieval/e5_question_user_v2.jsonl \
    --gold gold/gold_v2.json --out out/judge/e5_question_user
python -m chunkrag.judge numeric --prefix out/judge/e5_question_user
python -m chunkrag.judge llm --prefix out/judge/e5_question_user
python -m chunkrag.judge llm --prefix out/judge/e5_question_user --model qwen/qwen3.8-27b --tag qwen   # second judge, another model family (qwen3-32b was retired 2026-07-17)
python -m chunkrag.judge nli --prefix out/judge/e5_question_user --nli-model C:/models/mdeberta-xnli
```
All long runs append to CSV and resume when rerun. Every answer row logs the chunk ids, the
prompt sha256, the sha256 of the M19 helper code it ran, tokens, latency and the key slot used.

## Two-stage retrieval for cross-document questions (exploratory, 27 Nov)

`chunkrag.two_stage` adds a document-aware second stage to the same E5 retrieval (rules and
rationale in its docstring and in docs/analysis_plan.md). It needs only the existing `out/emb`
vectors (no new encoding, no API calls). Only cases whose context changes are regenerated:

```bash
python -m chunkrag.two_stage --retriever e5 --field question_user --emb out/emb \
    --dump out/retrieval/e5_question_user_2s.jsonl --out reports/two_stage_e5
python -m chunkrag.generate --retrieval out/retrieval/e5_question_user_2s.jsonl --changed-only \
    --out out/answers/e5_2s_question_user.csv
python -m chunkrag.judge prepare --answers out/answers/e5_2s_question_user.csv \
    --retrieval out/retrieval/e5_question_user_2s.jsonl --gold gold/gold_v2.json --out out/judge/e5_2s_question_user
python -m chunkrag.judge numeric --prefix out/judge/e5_2s_question_user
python -m chunkrag.judge llm --prefix out/judge/e5_2s_question_user
python -m chunkrag.judge llm --prefix out/judge/e5_2s_question_user --model qwen/qwen3.8-27b --tag qwen
```

v2 (28 Nov, `--protect-anchors`, see docs/analysis_plan.md) never drops the chunk that named the
added document; only cases whose context differs from v1 are regenerated:

```bash
python -m chunkrag.two_stage --retriever e5 --field question_user --emb out/emb --protect-anchors \
    --suffix _2s2 --dump out/retrieval/e5_question_user_2s2.jsonl --out reports/two_stage_e5_v2
python -m chunkrag.generate --retrieval out/retrieval/e5_question_user_2s2.jsonl --changed-only \
    --skip-same-as out/retrieval/e5_question_user_2s.jsonl --out out/answers/e5_2s2_question_user.csv
# judge prepare / numeric / llm / llm --tag qwen with prefix out/judge/e5_2s2_question_user, then
python tools/two_stage_analysis.py --v2
```

## Bylaw assistant (chat window)

A local chat window over the best configuration of the study (parent-child, E5, two-stage v2,
gpt-oss-120b with the M19 v24 prompt). Standard library only on top of the experiment's packages:

```bash
set M19_DIR=C:/path/M19-RAG-Judge-Benchmark
python -m chunkrag.assistant --model-path C:/models/multilingual-e5-large --keys-file Keys.env
# offline demo with the experiment's logged answers (gold questions only):
python -m chunkrag.assistant --replay out/answers/e5_question_user.csv
# real outputs on 8 new questions for the paper -> reports/assistant_samples.md
python tools/assistant_samples.py --model-path C:/models/multilingual-e5-large --keys-file Keys.env
```

The window opens at http://127.0.0.1:8765: domain filter, answer depth (Instant k=3, Deep k=5,
Deeper k=7), source chips per answer (dashed = added by stage 2), stars and like/dislike. Every
answer and rating is logged to out/assistant/log.jsonl.

## Controlled timing benchmark

20 gold questions x 5 strategies at k = 5 on the frozen contexts, sequential, rotating keys, with
Groq's server-side timings; rate-limited or retried calls are excluded:

```bash
python tools/timing_bench.py run --keys-file Keys.env      # ~100 calls, ~20 min, resumable
python tools/timing_bench.py report                        # -> reports/timing_bench.md
```

## Gold set versions

`gold/gold_v1.json` is the reviewed set the main generation run started from. `gold/gold_v2.json`
(built by `tools/make_gold_v2.py`) carries two reviewer-approved corrections:

* **Mali-Q01**: the user-wording paraphrase is reworded (v1 was ambiguous).
* **Mali-Q38**: relabelled from «بی‌پاسخ در متن» to a cross-document question
  (FM/F6/M62 + Mali/P1/M5); its user wording is unchanged, so its answers stand.

Judging always takes the reference answer from `--gold` (default v2) and the evidence from each
answer's own `chunk_ids`, so re-running retrieval later cannot change what an answer is judged on.
After the main generation run has finished, Mali-Q01 is regenerated once:

```bash
python -m chunkrag.embed --model "C:/models/multilingual-e5-large" --gold gold/gold_v2.json --out out/emb
python -m chunkrag.retrieval_eval --gold gold/gold_v2.json --retriever e5 --field question_user \
    --out reports/ret_e5_question_user_v2 --dump out/retrieval/e5_question_user_v2.jsonl
python -m chunkrag.generate --retrieval out/retrieval/e5_question_user_v2.jsonl --gold gold/gold_v2.json \
    --qids Mali-Q01 --out out/answers/e5_question_user_q01v2.csv
python tools/merge_answers.py --main out/answers/e5_question_user.csv \
    --new out/answers/e5_question_user_q01v2.csv --archive out/answers/archive/e5_question_user_q01v1.csv
```
Only the question embeddings are recomputed (the chunk embeddings are unchanged and skipped).

## Dataset versions

All experiments (chunks, embeddings, retrieval dumps, generated answers, judging) were run on the
git tag **`data-v1.0`**. After a colleague's proofreading, `data/` carries eight small corrections
(v1.1); none changes any gold question or reference answer:

| File | Correction |
| --- | --- |
| TVU_No_FM.md | hardship table, row 16 (heavy vehicles), grade 4: 13000 → **12000** km per month (checked against page 71 of the PDF) |
| TVU_MaliEdari.md | «مالیومعاملاتی» → «مالی و معاملاتی»; «عندالاقضا» → «عندالاقتضا» |
| TVU_FM.md | «آموزشگاه‌ها» → «آموزشکده‌ها» (article 59 table, two rows); «رئیس گروه یا» → «رئیس گروه و یا» (table header); «خواهد» → «خواهند» (article 78); «هرمقاله» → «هر مقاله»; «کتاب‌ها و یا» → «کتاب‌ها یا» (appendix 7) |

`out/chunks` and `out/emb` are deliberately **not** rebuilt from v1.1 until the experiments are
finished, so every result stays consistent with `data-v1.0`. To reproduce the paper exactly:
`git checkout data-v1.0`.
