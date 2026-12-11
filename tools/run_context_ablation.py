"""Prepare a controlled retrieval/context ablation for ChunKRAG.

Run from the ChunKRAG repository root after building chunks and E5 embeddings:
  python tools/run_context_ablation.py --emb out/emb --out out/retrieval/context_ablation.jsonl

Then generate answers. The ordinary generator below preserves the original matched-*k* design:
  PYTHONPATH=src python -m chunkrag.generate --retrieval out/retrieval/context_ablation.jsonl \
      --gold gold/gold_v2.json --keys-file Keys.env \
      --m19 "C:/path/to/M19-RAG-Judge-Benchmark" \
      --out out/answers/context_ablation.csv --ks 3,5,7

For the predeclared strict matched-context-token analysis, use the provenance-aware generator
and a *new* output path. It matches each (question, k) to the smallest `o200k_base` context
length among conditions, saves the exact (possibly mid-chunk) context sent to the model, and
writes a UTF-8 SHA-256 for later verification:
  PYTHONPATH=src python -m chunkrag.generate_matched_budget \
      --retrieval out/retrieval/context_ablation.jsonl --gold gold/gold_v2.json \
      --keys-file Keys.env --m19 "C:/path/to/M19-RAG-Judge-Benchmark" \
      --out out/answers/context_ablation_matched_provenance.csv --ks 3,5,7 \
      --matched-context-budget --context-tokenizer o200k_base --fixed-depth Deep

Conditions:
  pc_child_only : retrieve 90-word children and give only those children to the LLM.
  pc_parent     : retrieve children, collapse to distinct parents, give full parent articles.
  heading       : retrieve article-level heading chunks and give those chunks.

Important: the existing `context_ablation_matched_fixed_deep.csv` is a legacy matched-token
run. Its 714 truncated rows do not contain the precise context delivered to the model, so it
must not be used for publication-grade evidence judging. Do not append to it: rerun to the new
provenance-aware output path above, then run `chunkrag.judge prepare` against that output.
"""
import argparse, json, os
from chunkrag.retrieval_eval import Dense, load as load_jsonl


def load_json(path):
    with open(path, encoding='utf-8') as f: return json.load(f)


def main():
    ap=argparse.ArgumentParser()
    ap.add_argument('--gold', default='gold/gold_v2.json')
    ap.add_argument('--chunks', default='out/chunks')
    ap.add_argument('--emb', default='out/emb')
    ap.add_argument('--out', default='out/retrieval/context_ablation.jsonl')
    ap.add_argument('--field', default='question_user')
    ap.add_argument('--kmax', type=int, default=7)
    a=ap.parse_args()

    qs=load_json(a.gold)
    children=load_jsonl(os.path.join(a.chunks,'pc_children.jsonl'))
    parents=load_jsonl(os.path.join(a.chunks,'pc_parents.jsonl'))
    heading=load_jsonl(os.path.join(a.chunks,'heading.jsonl'))
    parent_by_id={p['id']:p for p in parents}

    child_ranker=Dense(a.emb,'pc_children',[x['id'] for x in children])
    heading_ranker=Dense(a.emb,'heading',[x['id'] for x in heading])

    os.makedirs(os.path.dirname(a.out) or '.',exist_ok=True)
    with open(a.out,'w',encoding='utf-8') as out:
      for q in qs:
        qid=q['id']
        # Dense.search returns indices into the exact indexed chunk list.
        child_indices=child_ranker.search(qid,a.field,len(children))
        ranked_children=[children[i] for i in child_indices]
        # Distinct parents, in the order of their best-matching child.
        seen=set(); ranked_parents=[]
        for c in ranked_children:
            pid=c['parent_id']
            if pid not in seen and pid in parent_by_id:
                seen.add(pid); ranked_parents.append(parent_by_id[pid])
            if len(ranked_parents)>=a.kmax: break
        h_indices=heading_ranker.search(qid,a.field,a.kmax)
        ranked_heading=[heading[i] for i in h_indices]

        for strategy, ranked in [('pc_child_only',ranked_children),
                                 ('pc_parent',ranked_parents),
                                 ('heading_article',ranked_heading)]:
            by_k={}
            for k in (3,5,7):
                by_k[str(k)]=[
                    {'id':c['id'],'text':c['text'],'n_words':c.get('n_words',len(c['text'].split())),
                     'refs':[r['uid'] for r in c.get('refs',[])]}
                    for c in ranked[:k]
                ]
            rec={'qid':qid,'strategy':strategy,'field':a.field,'retriever':'e5_ablation',
                 'chunks':by_k['7'],'chunks_by_k':by_k,'ablation':True}
            out.write(json.dumps(rec,ensure_ascii=False)+'\n')
    print(f'Wrote {a.out}; questions={len(qs)}; conditions=3; k=3,5,7')
    print('Check that out/emb/pc_children.npy, heading.npy and questions.npy were built from the same gold/chunk versions.')

if __name__=='__main__': main()
