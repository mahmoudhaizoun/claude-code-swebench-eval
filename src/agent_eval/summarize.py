"""Turn a SWE-bench grading report into a Markdown results page.

Inputs:
- ``tasks.jsonl``: the sampled tasks (repo, difficulty)
- the SWE-bench report JSON (``resolved_ids``, ``unresolved_ids`` ...)
- ``runs.jsonl``: cost, turns and time per task from ``run_agent``
- ``annotations/failures.csv``: your manual root-cause notes for each failure
"""

from __future__ import annotations

import argparse
import csv
import json
from collections import Counter, defaultdict
from pathlib import Path

OUTCOMES = (
    ("resolved_ids", "resolved"),
    ("unresolved_ids", "tests failed"),
    ("empty_patch_ids", "empty patch"),
    ("error_ids", "error"),
)


def outcome_by_instance(report: dict) -> dict[str, str]:
    out: dict[str, str] = {}
    for key, label in OUTCOMES:
        for iid in report.get(key, []):
            out.setdefault(iid, label)
    return out


def read_jsonl(path: Path) -> list[dict]:
    if not path.exists():
        return []
    return [json.loads(line) for line in path.read_text().splitlines() if line.strip()]


def read_annotations(path: Path) -> dict[str, dict]:
    if not path.exists():
        return {}
    with path.open(newline="") as f:
        return {row["instance_id"]: row for row in csv.DictReader(f) if row.get("instance_id")}


def pct(a: int, b: int) -> str:
    return f"{100 * a / b:.0f}%" if b else "n/a"


def cell(text: str) -> str:
    """Keep free text from breaking the Markdown table it goes into."""
    return " ".join(text.split()).replace("|", "\\|")


def build_markdown(
    tasks: list[dict], report: dict, runs: list[dict], notes: dict[str, dict]
) -> str:
    outcome = outcome_by_instance(report)
    run_by_id = {r["instance_id"]: r for r in runs}
    total = len(tasks)
    resolved = sum(outcome.get(t["instance_id"]) == "resolved" for t in tasks)

    lines = ["# Results", ""]
    lines.append(f"**Resolved: {resolved} / {total} ({pct(resolved, total)})**")
    costs = [r["total_cost_usd"] for r in runs if isinstance(r.get("total_cost_usd"), (int, float))]
    secs = [r["wall_seconds"] for r in runs if isinstance(r.get("wall_seconds"), (int, float))]
    if costs:
        mean = sum(costs) / len(costs)
        lines.append(f"Total cost: ${sum(costs):.2f} (mean ${mean:.2f} per task)")
    if secs:
        lines.append(f"Mean wall time: {sum(secs) / len(secs) / 60:.1f} min per task")
    lines.append("")

    for title, field in (("By repository", "repo"), ("By difficulty", "difficulty")):
        groups: dict[str, list[bool]] = defaultdict(list)
        for t in tasks:
            groups[t.get(field) or "unknown"].append(outcome.get(t["instance_id"]) == "resolved")
        lines += [f"## {title}", "", f"| {field} | resolved | total | rate |", "|---|---|---|---|"]
        for key in sorted(groups):
            ok = sum(groups[key])
            lines.append(f"| {key} | {ok} | {len(groups[key])} | {pct(ok, len(groups[key]))} |")
        lines.append("")

    cats = Counter(
        notes[t["instance_id"]].get("category") or "unlabelled"
        for t in tasks
        if outcome.get(t["instance_id"]) not in (None, "resolved") and t["instance_id"] in notes
    )
    unlabelled = sum(
        1 for t in tasks
        if outcome.get(t["instance_id"]) not in (None, "resolved") and t["instance_id"] not in notes
    )
    if unlabelled:
        cats["unlabelled"] += unlabelled
    if cats:
        lines += ["## Failure categories", "", "| category | count |", "|---|---|"]
        lines += [f"| {c} | {n} |" for c, n in cats.most_common()]
        lines.append("")

    lines += [
        "## Per task", "",
        "| instance | repo | difficulty | outcome | turns | cost | root cause |",
        "|---|---|---|---|---|---|---|",
    ]
    for t in tasks:
        iid = t["instance_id"]
        r = run_by_id.get(iid, {})
        cost = r.get("total_cost_usd")
        lines.append(
            f"| {iid} | {t.get('repo', '')} | {t.get('difficulty', '')} "
            f"| {outcome.get(iid, 'not graded')} | {r.get('num_turns', '')} "
            f"| {f'${cost:.2f}' if isinstance(cost, (int, float)) else ''} "
            f"| {cell(notes.get(iid, {}).get('root_cause') or '')} |"
        )
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> None:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--report", type=Path, required=True, help="SWE-bench report JSON")
    p.add_argument("--tasks", type=Path, default=Path("results/tasks.jsonl"))
    p.add_argument("--runs", type=Path, default=Path("results/runs.jsonl"))
    p.add_argument("--annotations", type=Path, default=Path("annotations/failures.csv"))
    p.add_argument("--out", type=Path, default=Path("results/RESULTS.md"))
    args = p.parse_args(argv)

    md = build_markdown(
        read_jsonl(args.tasks),
        json.loads(args.report.read_text()),
        read_jsonl(args.runs),
        read_annotations(args.annotations),
    )
    args.out.write_text(md)
    print(f"Wrote {args.out}")


if __name__ == "__main__":
    main()
