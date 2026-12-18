# Claude Code on real GitHub bugs

![CI](https://github.com/mahmoudhaizoun/claude-code-swebench-eval/actions/workflows/ci.yml/badge.svg)

How often does Claude Code fix a real bug, and what goes wrong when it doesn't?

This is a small harness for answering that. It samples tasks from
[SWE-bench Verified](https://www.swebench.com/) (GitHub issues from projects like django and
sympy, screened by humans), runs [Claude Code](https://docs.anthropic.com/en/docs/claude-code)
on each one, and grades the patches with the projects' own tests.

**Status:** the harness is written and unit tested. The 20-task run has not been done yet, so
there are no results to report.

## How it works

1. `select_tasks` picks 20 tasks with a fixed seed. It takes them from each repository in turn,
   because a plain random sample would be mostly django.
2. `run_agent` checks out the project at the commit before the fix and gives Claude Code the
   issue text. Only that one commit is fetched. A normal clone would include the later fix, and
   the agent could read it with `git log --all`.
3. Edits to test files are dropped from the patch.
4. The official `swebench` harness applies each patch in a container and runs the project's
   tests. A task is resolved if the failing tests now pass and the passing ones still do.
5. Failed tasks are read by hand against the reference fix and logged in
   [`annotations/failures.csv`](annotations/failures.csv).
6. `summarize` combines all of this into `results/RESULTS.md`: resolve rate by repository and
   difficulty, failure categories, cost and turns.

## Running it

> **Use a throwaway VM or container with no personal logins on it.** `make run` gives Claude
> Code unrestricted Bash and feeds it text from public GitHub issues. A malicious issue could
> get it to run commands on your machine.

You need Python 3.10+, Claude Code (signed in), Docker with about 120 GB free, and preferably an
x86_64 machine. SWE-bench support for arm64 is experimental.

```bash
make install        # pip install -e ".[run,dev]"
make select N=20    # writes results/tasks.jsonl
make run            # runs Claude Code on each task, can be resumed
make grade          # SWE-bench grading in Docker
make report         # writes results/RESULTS.md
```

To change the model or the time limit, call the runner directly:
`python -m agent_eval.run_agent --model <id> --timeout 1800`.

`swebench` is pinned to 5.0.2 because that release moved the grading report, and `make report`
depends on the new path.

## Failure categories

| category | meaning |
|---|---|
| wrong location | patched a symptom or a caller instead of the faulty code |
| incomplete fix | fixed the reported case but missed a related one the tests cover |
| regression | broke a test that used to pass |
| misread issue | solved a different problem |
| no patch | ran out of time or turns, or changed no code |
| environment | setup problem, unrelated to the agent's reasoning |

## Known limits

- 20 tasks gives a rough estimate. One task is worth five percentage points.
- The issues and their fixes are public, so the model may have seen them in training.
- The agent has network access and could look a fix up online. The runner doesn't check for that.
- Claude Code loads the user's own settings and `CLAUDE.md`, which can change results. A clean
  VM avoids this too.
- Results depend on the model and the Claude Code version. Both are saved for each task in
  `results/runs.jsonl`.
