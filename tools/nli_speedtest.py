"""Time the NLI judge's model on this machine (writes nothing).

    python tools/nli_speedtest.py       # times the model in float32 (as chunkrag.judge nli now loads it)

One judged case = 3 forward passes (reference forward/backward + one batch of ~5 evidence chunks),
so "seconds per case" ~ the three timings below added up.
"""
import os
import platform
import time

import torch
import transformers
from transformers import AutoModelForSequenceClassification, AutoTokenizer

MODEL = "MoritzLaurer/mDeBERTa-v3-base-mnli-xnli"
print(f"python {platform.python_version()} | torch {torch.__version__} | transformers {transformers.__version__}")
print(f"cpu count {os.cpu_count()} | torch threads {torch.get_num_threads()} | PYTORCH_JIT={os.environ.get('PYTORCH_JIT', '(unset)')}")

t = time.time()
tok = AutoTokenizer.from_pretrained(MODEL)
auto = AutoModelForSequenceClassification.from_pretrained(MODEL)
print(f"stored/auto dtype: {next(auto.parameters()).dtype}")
del auto
mdl = AutoModelForSequenceClassification.from_pretrained(MODEL, dtype=torch.float32).eval()
print(f"load {time.time() - t:.1f}s | fast tokenizer: {tok.is_fast} | timing dtype: {next(mdl.parameters()).dtype}")

prem = "متن آزمایشی آیین‌نامه دربارهٔ حقوق و مزایای اعضای هیئت علمی دانشگاه. " * 40
hyp = "پاسخ آزمایشی دربارهٔ حق‌التدریس اعضای هیئت علمی."


@torch.no_grad()
def run(n_pairs, label):
    enc = tok([prem] * n_pairs, [hyp] * n_pairs, truncation=True, max_length=512, padding=True, return_tensors="pt")
    t0 = time.time()
    mdl(**enc)
    print(f"{label}: {n_pairs} pair(s) x {enc['input_ids'].shape[1]} tokens -> {time.time() - t0:.1f}s")


run(1, "warm-up      ")
run(1, "reference    ")
run(1, "reference rev")
run(5, "evidence     ")
