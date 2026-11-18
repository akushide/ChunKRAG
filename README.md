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
  PYTHONPATH=src python -m chunkrag.retrieval_eval --gold gold/gold_v1.json --retriever $r --field $f \
      --out reports/ret_${r}_${f} --dump out/retrieval/${r}_${f}.jsonl
done; done
```
On Windows (cmd) use `set PYTHONPATH=src` once and run the same `python -m ...` lines.
Chunks are embedded with the prefix `passage: ` and questions with `query: ` (E5 convention).
Search is exact cosine over normalised vectors (no vector database needed at this size).
`out/retrieval/*.jsonl` holds the top-7 chunks per question and strategy; the answer-generation
stage reads it, so every strategy, k and wording is answered from a fixed, logged context.
