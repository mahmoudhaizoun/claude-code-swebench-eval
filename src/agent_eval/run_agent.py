"""Run Claude Code (headless) on each task and save its patch as a SWE-bench prediction.

For every task the script:
1. checks out the project at the task's ``base_commit`` in a fresh work directory
   that holds no later history, so the real fix is not sitting in ``git log``,
2. runs ``claude -p`` with the issue text and lets it edit the code,
3. saves ``git diff`` as the prediction, plus model, version, cost, turns and time
   in ``runs.jsonl``.

Finished tasks are skipped, so the script can be stopped and resumed. A run where
Claude Code itself errors out and leaves no patch is not saved, so it is retried.

Claude Code runs in a throwaway Docker container (see ``Dockerfile``) that can only see
the task's checkout. ``--no-sandbox`` gives it unrestricted Bash on this machine, so only
use that inside a VM you can delete.
"""

from __future__ import annotations

import argparse
import json
import os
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
        url = f"https://github.com/{task['repo']}.git"
        git(["clone", "--quiet", url, str(mirror.resolve())], cache)
    if workdir.exists():
        shutil.rmtree(workdir)
    # Fetch the one commit instead of cloning: a clone also carries the later fix.
    workdir.mkdir(parents=True)
    git(["init", "--quiet"], workdir)
    git(["fetch", "--quiet", "--depth", "1", mirror.resolve().as_uri(), task["base_commit"]],
        workdir)
    git(["checkout", "--quiet", "--detach", "FETCH_HEAD"], workdir)
    (workdir / ".git" / "FETCH_HEAD").unlink()  # names the mirror's path


def collect_patch(workdir: Path, base_commit: str, exclude_tests: bool = True) -> str:
    git(["add", "-A"], workdir)
    changed = git(["diff", "--cached", "--name-only", "-z", base_commit], workdir).split("\0")
    keep = [f for f in changed if f and not (exclude_tests and is_test_path(f))]
    if not keep:
        return ""
    return git(["diff", "--cached", base_commit, "--", *keep], workdir)


def save_git(workdir: Path) -> Path:
    saved = workdir.with_name(workdir.name + ".git")
    if saved.exists():
        shutil.rmtree(saved)
    shutil.copytree(workdir / ".git", saved)
    return saved


def restore_git(workdir: Path, saved: Path) -> None:
    """Put back the original ``.git``.

    The agent can write to it, and settings such as ``core.fsmonitor`` would make the
    ``git add`` in ``collect_patch`` run the agent's commands outside the sandbox.
    """
    dot_git = workdir / ".git"
    if dot_git.is_symlink() or dot_git.is_file():
        dot_git.unlink()
    elif dot_git.exists():
        shutil.rmtree(dot_git)
    shutil.move(saved, dot_git)


def sandbox_prefix(workdir: Path, image: str, name: str) -> list[str]:
    """``docker run`` prefix: mounts only the checkout and passes only the API key."""
    return [
        "docker", "run", "--rm", "--name", name,
        "--cap-drop", "ALL", "--security-opt", "no-new-privileges",
        "--user", f"{os.getuid()}:{os.getgid()}",
        "-v", f"{workdir.resolve()}:/work", "-w", "/work",
        "-e", "ANTHROPIC_API_KEY", "-e", "HOME=/tmp",
        image,
    ]


def remove_container(name: str, attempts: int = 10) -> None:
    """Remove the container and confirm it is gone, so nothing can still edit the checkout."""
    for _ in range(attempts):
        subprocess.run(["docker", "rm", "-f", name], capture_output=True, check=False)
        left = subprocess.run(
            ["docker", "ps", "-aq", "--filter", f"name=^/{name}$"],
            capture_output=True, text=True, check=True,
        ).stdout.strip()
        if not left:
            return
        time.sleep(1)
    raise RuntimeError(f"container {name} is still running; stopping")


def run_claude(
    prompt: str,
    workdir: Path,
    model: str | None,
    timeout: int,
    image: str | None,
    max_usd: float,
) -> dict:
    cmd = [
        "claude", "-p", prompt,
        "--output-format", "json",
        "--permission-mode", "acceptEdits",
        "--allowedTools", "Read,Edit,Write,Glob,Grep,Bash",
        "--max-budget-usd", str(max_usd),
    ]
    if model:
        cmd += ["--model", model]
    container = f"agent-eval-{workdir.name}"
    if image:
        cmd = sandbox_prefix(workdir, image, container) + cmd
    start = time.monotonic()
    try:
        proc = subprocess.run(
            cmd, cwd=workdir, capture_output=True, text=True, timeout=timeout, check=False
        )
        status = "ok" if proc.returncode == 0 else f"exit_{proc.returncode}"
        out = proc.stdout
    except subprocess.TimeoutExpired as e:
        status, out = "timeout", e.stdout
    finally:
        if image:  # stopping the docker client does not stop the container
            remove_container(container)
    meta = {"status": status, "wall_seconds": round(time.monotonic() - start, 1)}
    try:
        data = json.loads(out)
        for key in ("total_cost_usd", "num_turns", "duration_ms", "is_error"):
            if key in data:
                meta[key] = data[key]
        meta["models"] = sorted(data.get("modelUsage", {}))
    except (json.JSONDecodeError, TypeError, AttributeError):
        pass
    return meta


def claude_version(image: str | None) -> str:
    prefix = ["docker", "run", "--rm", image] if image else []
    return subprocess.run(
        [*prefix, "claude", "--version"], check=True, capture_output=True, text=True
    ).stdout.strip()


def should_retry(meta: dict, patch: str) -> bool:
    """True when Claude Code failed (not signed in, API error) instead of finding no fix."""
    failed = meta["status"].startswith("exit_") or meta.get("is_error", False)
    return failed and not patch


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
    p.add_argument("--max-usd", type=float, default=5, help="spending cap per task")
    p.add_argument("--image", default="agent-eval-sandbox", help="Docker image for the agent")
    p.add_argument("--no-sandbox", action="store_true",
                   help="run directly on this machine (only inside a throwaway VM)")
    args = p.parse_args(argv)

    image = None if args.no_sandbox else args.image
    if image and not os.environ.get("ANTHROPIC_API_KEY"):
        p.error("set ANTHROPIC_API_KEY; the sandbox cannot use your Claude Code login")
    args.out_dir.mkdir(parents=True, exist_ok=True)
    preds_path = args.out_dir / "predictions.jsonl"
    runs_path = args.out_dir / "runs.jsonl"
    done = load_done(preds_path)
    tasks = [json.loads(line) for line in args.tasks.read_text().splitlines() if line]

    version = claude_version(image)
    for i, task in enumerate(tasks, 1):
        iid = task["instance_id"]
        if iid in done:
            print(f"[{i}/{len(tasks)}] {iid}: already done, skipping")
            continue
        print(f"[{i}/{len(tasks)}] {iid}: running")
        wd = args.work / iid
        prepare_checkout(task, args.work / "_cache", wd)
        saved = save_git(wd)
        prompt = PROMPT.format(**task)
        meta = run_claude(prompt, wd, args.model, args.timeout, image, args.max_usd)
        restore_git(wd, saved)
        patch = collect_patch(wd, task["base_commit"])
        if should_retry(meta, patch):
            print(f"    Claude Code failed ({meta['status']}), not saved; rerun to retry")
            continue
        meta.update(
            instance_id=iid,
            claude_version=version,
            sandboxed=image is not None,
            patch_lines=patch.count("\n"),
        )
        with preds_path.open("a") as f:
            f.write(json.dumps(
                {"instance_id": iid, "model_name_or_path": args.label, "model_patch": patch}
            ) + "\n")
        with runs_path.open("a") as f:
            f.write(json.dumps(meta) + "\n")
        print(f"    {meta['status']}, {meta['patch_lines']} patch lines")


if __name__ == "__main__":
    main()
