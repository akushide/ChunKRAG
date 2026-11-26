# ChunKRAG — analysis plan for the judged answers (fixed before judging finished)

Recorded on 2026-11-23, when the LLM judges had scored about 680 of 1,800 cases and no per-strategy
analysis of the LLM verdicts had been run. Git history dates this file.

## Units

1,800 cases = 120 gold questions (gold_v2) × 5 chunking strategies × k ∈ {3, 5, 7}; E5 retrieval,
user-language questions; answers by the M19 v24 platform (gpt-oss-120b), experiments pinned to the
git tag `data-v1.0`.

## Primary outcomes (per case)

1. **Strict correctness** — the reference-based LLM verdict (`llm_ref_verdict == "correct"`),
   reported for each judge (gpt-oss-120b, qwen3.8-27b) and for their agreement.
2. **Material error** — `llm_ref_verdict == "incorrect"` and `llm_ref_error_type` ∈
   {contradiction, numerical, conditional, irrelevant}. An `omission` verdict alone is not a material
   error: the gold references are deliberately complete, and the M19 judge counts every missing
   secondary detail as an omission.
3. **Continuous score** — `llm_ref_score` (0–1), reported beside 1 and 2.

Answerable questions only (112). An abstention («پاسخ در اطلاعات موجود یافت نشد») on an answerable
question counts as not correct and not a material error; it is reported as its own rate.

## Secondary outcomes

* **Abstention quality** — on the 8 unanswerable questions, the share of correct abstentions.
* **Faithfulness** — evidence-only LLM verdict and NLI evidence entailment, on cases that gave an
  answer (abstentions excluded, because the two judges treat them differently).
* **Retrieval vs reading failure** — for abstentions on answerable questions, whether every gold
  article was in the generator's context (reading failure) or not (retrieval failure).
* **Numeric flag** from M19 v3.

## Missing values

`judge_error` verdicts (no valid JSON after the plain-text retry; logged in
`*_json_fallback.log`) are missing for that judge and that call; their count is reported. No
imputation.

## Statistics

* Strategy effects within each k, and k effects within each strategy.
* Paired comparisons with a cluster bootstrap over questions (10,000 resamples, 95% percentile CI),
  since the 15 cases of a question are not independent; parent_child vs each other strategy is the
  pre-specified contrast (it was best in retrieval, stage 1).
* Inter-judge agreement: raw agreement and Cohen's κ on strict correctness; Spearman ρ on scores.
* Breakdown by question type and difficulty, descriptive only.
* A human check of a stratified sample (by strategy and judge verdict) to estimate judge accuracy.

## Judge settings that differ from the ESWA benchmark (and why)

* LLM evidence judge and NLI see exactly the text the generator saw (no 900 / 1,500-character cut
  per chunk), so long-chunk strategies are not penalised; NLI reads that text in 1,000-character
  windows (stride 800), maximum over windows. Prompt versions `+fullev`, `+win1000`.
* NLI model loaded in float32 (transformers 5 otherwise loads the stored float16 weights).
* Second judge `qwen/qwen3.8-27b` (qwen3-32b was retired by Groq on 2026-07-17).

## Amendment, 2026-11-26 (after the human review, before the last 91 gpt-oss cases)

The human review of 140 blinded answers (`reports/human_validation.md`) showed that the judges'
"correct" is reliable (94–95% confirmed) but their "incorrect" is not (about half of those answers
were fully correct for the reviewer), and that the "material error" outcome (primary outcome 2)
confirms as a human-judged error in only 18–19% of cases. Therefore:

* Primary outcome 2 is reported, but as a judge-based quantity whose validity failed; it is not used
  to rank strategies.
* Added (labelled post hoc in the paper): **judge-calibrated human estimates**. Each answered case is
  given the human label distribution of its judge-agreement pattern (A both correct, B both material,
  C both incorrect otherwise, D disagreement), estimated from the weighted human sample; abstentions
  count as not correct. Shares of fully correct / incomplete / erroneous answers per strategy and k
  follow, with a bootstrap that resamples both the questions and the human sample. A check of whether
  the pattern rates differ by strategy and by bylaw is reported with it.
