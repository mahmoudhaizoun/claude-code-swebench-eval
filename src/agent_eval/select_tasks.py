"""Pick a reproducible sample of SWE-bench Verified tasks.

The sample is spread across repositories (round-robin) so one large project,
such as django, cannot dominate the results.
"""

from __future__ import annotations

import argparse
import json
import random
from collections import defaultdict
from collections.abc import Iterable
from pathlib import Path

DATASET = "SWE-bench/SWE-bench_Verified"
KEEP_FIELDS = (
    "instance_id",
    "repo",
    "base_commit",
    "problem_statement",
    "difficulty",
    "FAIL_TO_PASS",
    "PASS_TO_PASS",
)


def sample_instances(
    rows: Iterable[dict],
    n: int,
    seed: int = 0,
    difficulties: set[str] | None = None,
) -> list[dict]:
    """Return ``n`` rows, spread evenly across repos, in a stable order."""
    by_repo: dict[str, list[dict]] = defaultdict(list)
    for row in rows:
        if difficulties and row.get("difficulty") not in difficulties:
            continue
        by_repo[row["repo"]].append(row)

    rng = random.Random(seed)
    for repo_rows in by_repo.values():
        repo_rows.sort(key=lambda r: r["instance_id"])
        rng.shuffle(repo_rows)

    picked: list[dict] = []
    repos = sorted(by_repo)
    while len(picked) < n and any(by_repo[r] for r in repos):
        for repo in repos:
            if by_repo[repo] and len(picked) < n:
                picked.append(by_repo[repo].pop())
    return sorted(picked, key=lambda r: r["instance_id"])


def trim(row: dict) -> dict:
    return {k: row[k] for k in KEEP_FIELDS if k in row}


def main(argv: list[str] | None = None) -> None:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("-n", type=int, default=20, help="number of tasks (default 20)")
    p.add_argument("--seed", type=int, default=0)
    p.add_argument(
        "--difficulty",
        action="append",
        help='keep only this difficulty, e.g. "<15 min fix" (repeatable)',
    )
    p.add_argument("--out", type=Path, default=Path("results/tasks.jsonl"))
    args = p.parse_args(argv)

    from datasets import load_dataset  # heavy import, only needed here

    rows = load_dataset(DATASET, split="test")
    tasks = sample_instances(rows, args.n, args.seed, set(args.difficulty or []))
    args.out.parent.mkdir(parents=True, exist_ok=True)
    with args.out.open("w") as f:
        for t in tasks:
            f.write(json.dumps(trim(t)) + "\n")
    print(f"Wrote {len(tasks)} tasks to {args.out}")


if __name__ == "__main__":
    main()
