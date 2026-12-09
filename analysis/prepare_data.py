"""Build the evaluation sets from Quora Question Pairs (GLUE QQP, validation split).

Writes (not committed, re-created from the public dataset with a fixed seed):
  data/qqp_pairs.jsonl   labelled pairs for the cache threshold sweep (1 = same question)
  data/workload.jsonl    request stream for the load test: seed questions, then follow-ups
                         that are either QQP duplicates of a seed (should hit) or new questions
"""

import argparse
import json
import random
from pathlib import Path

from datasets import load_dataset

ROOT = Path(__file__).resolve().parent.parent


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--pairs", type=int, default=2000)
    p.add_argument("--seeds", type=int, default=100, help="unique questions at the start of the workload")
    p.add_argument("--seed", type=int, default=0)
    args = p.parse_args()

    rng = random.Random(args.seed)
    ds = load_dataset("nyu-mll/glue", "qqp", split="validation")
    rows = [r for r in ds if 20 <= len(r["question1"]) <= 200 and 20 <= len(r["question2"]) <= 200]
    rng.shuffle(rows)

    # Balanced labelled pairs for the threshold sweep.
    pos = [r for r in rows if r["label"] == 1][: args.pairs // 2]
    neg = [r for r in rows if r["label"] == 0][: args.pairs // 2]
    pairs = [{"cached": r["question1"], "query": r["question2"], "label": r["label"]} for r in pos + neg]
    rng.shuffle(pairs)

    # Workload: seed questions, then an equal number of follow-ups, half duplicates, half unseen.
    used = {id(r) for r in pos + neg}
    dup = [r for r in rows if r["label"] == 1 and id(r) not in used][: args.seeds]
    fresh = [r["question1"] for r in rows if r["label"] == 0 and id(r) not in used][: args.seeds // 2]
    seeds = [{"prompt": r["question1"], "kind": "seed"} for r in dup]
    follow = [{"prompt": r["question2"], "kind": "duplicate"} for r in dup[: args.seeds // 2]]
    follow += [{"prompt": q, "kind": "new"} for q in fresh]
    rng.shuffle(seeds)
    rng.shuffle(follow)
    workload = [dict(w, id=f"r{i}") for i, w in enumerate(seeds + follow)]

    data = ROOT / "data"
    for name, items in [("qqp_pairs.jsonl", pairs), ("workload.jsonl", workload)]:
        with open(data / name, "w") as f:
            f.writelines(json.dumps(x) + "\n" for x in items)
        print(f"wrote {len(items)} rows to data/{name}")


if __name__ == "__main__":
    main()
