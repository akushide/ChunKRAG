"""Swap regenerated rows into the main answers CSV (used for Mali-Q01 after gold_v2).

    python tools/merge_answers.py --main out/answers/e5_question_user.csv \
        --new out/answers/e5_question_user_q01v2.csv --archive out/answers/archive/e5_question_user_q01v1.csv

Every case_id in --new must already exist in --main; the old rows go to --archive, the new rows take
their place (same position), and the row count of --main is unchanged.
"""
import argparse
import csv
import os


def read(path):
    with open(path, encoding="utf-8-sig", newline="") as f:
        rd = csv.DictReader(f)
        return rd.fieldnames, list(rd)


def write(path, fields, rows):
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    with open(path, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        w.writerows(rows)


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--main", required=True)
    ap.add_argument("--new", required=True)
    ap.add_argument("--archive", required=True)
    a = ap.parse_args(argv)
    fields, main_rows = read(a.main)
    _, new_rows = read(a.new)
    new = {r["case_id"]: r for r in new_rows}
    have = {r["case_id"] for r in main_rows}
    unknown = sorted(set(new) - have)
    if unknown:
        raise SystemExit(f"not in main: {unknown}")
    old = [r for r in main_rows if r["case_id"] in new]
    write(a.archive, fields, old)
    merged = [new[r["case_id"]] if r["case_id"] in new else r for r in main_rows]
    write(a.main, fields, merged)
    print(f"replaced {len(old)} rows; old rows -> {a.archive}; {len(merged)} rows in {a.main}")


if __name__ == "__main__":
    main()
