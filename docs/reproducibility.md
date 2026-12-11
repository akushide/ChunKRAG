# بازتولیدپذیری ChunKRAG

این راهنما میان سه سطح از بازتولیدپذیری تمایز می‌گذارد. «بازپخشِ تحلیل» یعنی بازتولید جدول‌ها و شکل‌ها از فایل‌های retrieval، پاسخ و داوری ذخیره‌شده. «بازسازیِ بازیابی» یعنی ساخت دوبارهٔ پیکره، چانک‌ها و بردارهای E5 و تولید retrieval dumpهای تازه. «اجرای کامل» شامل تولید پاسخ و داوری APIمحور نیز می‌شود و، علاوه بر کد و داده، به مدل‌های محلی، revision دقیق M19 و دسترسی پایدار به سرویس مدل نیاز دارد. دو سطح آخر ممکن است به‌علت تغییر نسخهٔ کتابخانه، وزن مدل یا سرویس بیرونی خروجی یکسان بیتی ندهند؛ بنابراین برای داوری مقاله، بازپخش خروجی‌های فریز‌شده و کنترل hashها مبنای اصلی است.

## پیش‌نیازها و ردّگیری نسخه‌ها

پروژه Python 3.10 یا جدیدتر را اعلام می‌کند. برای مراحل embedding، generation و judging، وابستگی‌های `requirements-rag.txt` را نصب کنید. اجرای strict matched-token علاوه بر آن به `tiktoken` نیاز دارد. مدل dense همان `multilingual-e5-large` است؛ متن چانک‌ها با پیشوند `passage: ` و پرسش‌ها با `query: ` رمزگذاری می‌شوند. بردارها L2-normalized و جست‌وجو cosine دقیق است.

کد platform و داورهای M19 از clone محلی `M19-RAG-Judge-Benchmark` در commit `80909319144f4dc871c6c35f9c5359bc8392c8a7` فقط خوانده می‌شود. متغیر `M19_DIR` یا گزینهٔ `--m19` باید به آن clone اشاره کند. هش helperهای استخراج‌شده از M19 در هر سطر پاسخ ثبت می‌شود. کلیدهای API در `Keys.env` قرار می‌گیرند و عمداً در Git و manifest وارد نمی‌شوند.

`data-v1.0` فقط snapshot قدیمی داده است و به‌تنهایی release بازتولیدپذیر کامل نیست: تحلیل نهایی، ابزار اعتبارسنجی انسانی و برخی خروجی‌های نهایی پس از آن ایجاد شده‌اند. پیش از ارسال مقاله باید یک commit تمیز و immutable برای release بسازید و tag آن را ثبت کنید؛ README یا مقاله نباید صرفاً دستور `git checkout data-v1.0` را معادل بازتولید کامل معرفی کند.

## manifest بازتولیدپذیری

در ریشهٔ مخزن دستور زیر را پس از هر تغییر release-level اجرا کنید:

```bash
PYTHONPATH=src python tools/make_repro_manifest.py \
  --out reports/reproducibility_manifest.json
```

manifest شامل commit فعلی Git، وضعیت working tree، فهرست تغییرهای معنایی با `git diff --ignore-space-at-eol`، نسخهٔ Python و بسته‌های نصب‌شده، مدل‌ها و revision خارجی، SHA-256 و اندازهٔ فایل‌های کد/داده/خروجی‌های پژوهشی، و metadata و hash دارایی‌های embedding است. `Keys.env`، فایل‌های `.env`، لاگ تعاملی `out/assistant`، virtual environment، فایل‌های manuscript/Office/PDF/ZIP، Git internals و خود manifest در آن وارد نمی‌شوند. حذف خود manifest از inventory مانع مسئلهٔ خود-هش می‌شود.

هش‌ها بر byte خام محاسبه می‌شوند؛ تبدیل CRLF/LF hash را عوض می‌کند، حتی اگر متن از نظر علمی یکسان باشد. در این حالت برای تشخیص تغییر محتوایی از این دستور استفاده کنید:

```bash
git diff --ignore-space-at-eol --name-only
```

بردارهای `out/emb/` در `.gitignore` هستند. manifest وجود، اندازه و SHA-256 بردارها و فایل‌های شناسه را ثبت می‌کند، اما برای release عمومی باید آن‌ها را جداگانه در archive پایدار قرار دهید یا با metadata مربوطه دوباره بسازید.

## بازپخش خروجی‌های موجود

برای بررسی صحت یک release، ابتدا manifest آن را تولید یا دریافت کنید، سپس hash فایل‌های inventory را با نسخهٔ release مقایسه کنید. گزارش‌های retrieval از dumpهای `out/retrieval/` و گزارش‌های تولید/داوری از `out/answers/` و `out/judge/` بازپخش می‌شوند. در تحلیل اصلی، verdictهای LLM و برآوردهای calibrated باید مطابق `docs/analysis_plan.md` و `tools/final_analysis.py` تولید شوند. قبل از نقل هر عدد، تعداد سطرهای answers/judge و نسخهٔ gold (`gold_v2`) را کنترل کنید.

## بازسازی retrieval

پس از تهیهٔ داده و وزن مدل، مسیر کلی چنین است:

```bash
PYTHONPATH=src python -m chunkrag.build --data data --out out
PYTHONPATH=src python -m chunkrag.embed --model "C:/models/multilingual-e5-large" \
  --chunks out/chunks --gold gold/gold_v2.json --out out/emb
PYTHONPATH=src python -m chunkrag.retrieval_eval --gold gold/gold_v2.json \
  --retriever e5 --field question_user --out reports/ret_e5_question_user_v2 \
  --dump out/retrieval/e5_question_user_v2.jsonl
```

قبل از overwrite کردن هر artifact فریز‌شده، آن را با manifest مقایسه و در مسیر خروجی جدید اجرا کنید. وجود metadata embedding به‌تنهایی معادل یکسان بودن byteهای منبع نیست؛ خصوصاً تبدیل line ending می‌تواند hash خام را تغییر دهد.

## تولید، evidence و strict context budget

در حالت استاندارد، `chunk_ids` و retrieval dump فریز‌شده مسیر evidence را مشخص می‌کنند. در آزمایش matched-token، ترکیب‌های مختلف ممکن است پس از token truncation در میانهٔ چانک یا حتی tag سند قطع شوند؛ بازسازی evidence از `chunk_ids` در این حالت دقیق نیست. بنابراین generator جدید `chunkrag.generate_matched_budget` متن دقیق context ارسال‌شده، `context_sha256`، و hash/اندازهٔ context پیش از برش را ثبت می‌کند. `chunkrag.judge prepare` در صورت وجود این hash، متن ذخیره‌شده را hash-check کرده و همان را evidence معتبر می‌داند.

برای اجرای strict ablation، خروجی تازه انتخاب کنید؛ schema جدید عمداً به فایل CSV قدیمی append نمی‌شود:

```bash
PYTHONPATH=src python -m chunkrag.generate_matched_budget \
  --retrieval out/retrieval/context_ablation.jsonl --gold gold/gold_v2.json \
  --m19 "C:/path/to/M19-RAG-Judge-Benchmark" --keys-file Keys.env \
  --out out/answers/context_ablation_matched_provenance.csv --ks 3,5,7 \
  --matched-context-budget --context-tokenizer o200k_base --fixed-depth Deep
PYTHONPATH=src python -m chunkrag.judge prepare \
  --answers out/answers/context_ablation_matched_provenance.csv \
  --retrieval out/retrieval/context_ablation.jsonl --gold gold/gold_v2.json \
  --out out/judge/context_ablation_matched_provenance
```

`out/answers/context_ablation_matched_fixed_deep.csv` یک artifact تاریخی است. 714 سطر truncated آن فاقد `context_text` و `context_sha256` هستند و نباید برای claim مبتنی بر evidence دقیقِ context بریده‌شده به کار روند. نگه‌داشتن آن برای traceability درست است، اما ارزیابی publication-grade مستلزم rerun provenance-aware است.

## کنترل نهایی پیش از release

همهٔ آزمون‌های در دسترس را با Python 3.10 اجرا کنید و testهای وابسته به clone محلی M19 را فقط پس از فراهم‌کردن آن clone به‌عنوان testهای تکمیلی اجرا کنید. سپس manifest را regenerate کنید، آن را در JSON parser اعتبارسنجی کنید، وضعیت Git و diff معنایی را مرور کنید، و release commit/tag و archive مستقل بردارها را ثبت کنید. هیچ کلید API یا فایل `.env` را به گزارش، manifest یا release archive اضافه نکنید.
