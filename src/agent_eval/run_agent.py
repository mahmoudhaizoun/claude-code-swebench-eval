"""Run Claude Code (headless) on each task and save its patch as a SWE-bench prediction.

For every task the script:
1. checks out the project at the task's ``base_commit`` in a fresh work directory,
2. runs ``claude -p`` with the issue text and lets it edit the code,
3. saves ``git diff`` as the prediction, plus cost, turns and time in ``runs.jsonl``.

Already-finished tasks are skipped, so the script can be stopped and resumed.
"""

from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import time
from pathlib import Path

PROMPT = """You are working in a checkout of the {repo} repository.
Resolve the GitHub issue below by editing the source code.

Rules:
- Change only non-test source files. Do not add or edit tests.
- Keep the change minimal and in the project's style.
- You may run the existing test suite or small scripts to check your fix.

<issue>
{problem_statement}
</issue>
"""

TEST_DIRS = {"tests", "test", "testing"}


def is_test_path(path: str) -> bool:
    parts = Path(path).parts
    name = parts[-1] if parts else ""
    return (
        any(part in TEST_DIRS for part in parts[:-1])
        or name.startswith("test_")
        or name == "conftest.py"
    )


def git(args: list[str], cwd: Path) -> str:
    return subprocess.run(
        ["git", *args], cwd=cwd, check=True, capture_output=True, text=True
    ).stdout


def prepare_checkout(task: dict, cache: Path, workdir: Path) -> None:
    mirror = cache / task["repo"].replace("/", "__")
    if not mirror.exists():
        cache.mkdir(parents=True, exist_ok=True)
        git(["clone", "--quiet", f"https://github.com/{task['repo']}.git", str(mirror)], cache)
    if workdir.exists():
        shutil.rmtree(workdir)
    git(["clone", "--quiet", "--shared", str(mirror), str(workdir)], cache)
    git(["checkout", "--quiet", task["base_commit"]], workdir)


def collect_patch(workdir: Path, base_commit: str, exclude_tests: bool = True) -> str:
    git(["add", "-A"], workdir)
    changed = git(["diff", "--cached", "--name-only", base_commit], workdir).split()
    keep = [f for f in changed if not (exclude_tests and is_test_path(f))]
    if not keep:
        return ""
    return git(["diff", "--cached", base_commit, "--", *keep], workdir)


def run_claude(prompt: str, workdir: Path, model: str | None, timeout: int) -> dict:
    cmd = [
        "claude", "-p", prompt,
        "--output-format", "json",
        "--permission-mode", "acceptEdits",
        "--allowedTools", "Read,Edit,Write,Glob,Grep,Bash",
    ]
    if model:
        cmd += ["--model", model]
    start = time.monotonic()
    try:
        proc = subprocess.run(
            cmd, cwd=workdir, capture_output=True, text=True, timeout=timeout, check=False
        )
        status = "ok" if proc.returncode == 0 else f"exit_{proc.returncode}"
        out = proc.stdout
    except subprocess.TimeoutExpired as e:
        status, out = "timeout", (e.stdout or b"").decode(errors="replace")
    meta = {"status": status, "wall_seconds": round(time.monotonic() - start, 1)}
    try:
        data = json.loads(out)
        for key in ("total_cost_usd", "num_turns", "duration_ms", "is_error"):
            if key in data:
                meta[key] = data[key]
    except (json.JSONDecodeError, TypeError):
        pass
    return meta


def load_done(path: Path) -> set[str]:
    if not path.exists():
        return set()
    return {json.loads(line)["instance_id"] for line in path.read_text().splitlines() if line}


def main(argv: list[str] | None = None) -> None:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--tasks", type=Path, default=Path("results/tasks.jsonl"))
    p.add_argument("--out-dir", type=Path, default=Path("results"))
    p.add_argument("--work", type=Path, default=Path("workdirs"))
    p.add_argument("--model", default=None, help="Claude model id; default is Claude Code's")
    p.add_argument("--label", default="claude-code", help="model_name_or_path in predictions")
    p.add_argument("--timeout", type=int, default=1800, help="seconds per task")
    args = p.parse_args(argv)

    preds_path = args.out_dir / "predictions.jsonl"
    runs_path = args.out_dir / "runs.jsonl"
    done = load_done(preds_path)
    tasks = [json.loads(line) for line in args.tasks.read_text().splitlines() if line]

    for i, task in enumerate(tasks, 1):
        iid = task["instance_id"]
        if iid in done:
            print(f"[{i}/{len(tasks)}] {iid}: already done, skipping")
            continue
        print(f"[{i}/{len(tasks)}] {iid}: running")
        wd = args.work / iid
        prepare_checkout(task, args.work / "_cache", wd)
        meta = run_claude(PROMPT.format(**task), wd, args.model, args.timeout)
        patch = collect_patch(wd, task["base_commit"])
        meta.update(instance_id=iid, patch_lines=patch.count("\n"))
        with preds_path.open("a") as f:
            f.write(json.dumps(
                {"instance_id": iid, "model_name_or_path": args.label, "model_patch": patch}
            ) + "\n")
        with runs_path.open("a") as f:
            f.write(json.dumps(meta) + "\n")
        print(f"    {meta['status']}, {meta['patch_lines']} patch lines")


if __name__ == "__main__":
    main()
