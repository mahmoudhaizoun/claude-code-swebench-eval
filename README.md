# Claude Code on real GitHub bugs

![CI](https://github.com/mahmoudhaizoun/claude-code-swebench-eval/actions/workflows/ci.yml/badge.svg)

How often does Claude Code fix a real bug, and what goes wrong when it doesn't?

This is a small harness for answering that. It samples tasks from
[SWE-bench Verified](https://www.swebench.com/) (GitHub issues from projects like django and
sympy, screened by humans), runs [Claude Code](https://docs.anthropic.com/en/docs/claude-code)
on each one, and grades the patches with the projects' own tests.

## Results

Claude Code (Sonnet 5.5) fixed **13 of 20** bugs (65%) for $0.80 in total. I compared the other
seven patches with the official fixes and the test logs:

| category | tasks | what happened |
|---|---|---|
| environment | 3 | the tests hit certificate errors or a rate limit, or needed a constant the issue never mentions |
| wrong location | 2 | the patch worked around the faulty code or changed a different module |
| incomplete fix | 2 | the patch had part of the official fix and missed the rest |

In the three environment failures the patch looks right, but that isn't proven. The next step is to
run the official fixes on the same setup and see whether the same tests fail. They still count as
failures in the 65%.

Every task is in [`results/RESULTS.md`](results/RESULTS.md), and the reasoning for each failure is
in [`annotations/failures.csv`](annotations/failures.csv).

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

You need Python 3.10+, an Anthropic API key, Docker with about 120 GB free, and preferably an
x86_64 machine. SWE-bench support for arm64 is experimental.

```bash
export ANTHROPIC_API_KEY=...
make install        # pip install -e ".[run,dev]"
make select N=20    # writes results/tasks.jsonl
make run            # builds the sandbox, runs Claude Code on each task, can be resumed
make grade          # SWE-bench grading in Docker
make report         # writes results/RESULTS.md
```

To change the model or the time limit, call the runner directly:
`python -m agent_eval.run_agent --model <id> --timeout 1800`.

Each task stops after $5 of API use. Change that with `make run MAX_USD=2`. `swebench` is pinned
because its options and report format change between versions.

### On GitHub

The "Run evaluation" workflow does all of this on a GitHub runner, for up to 20 tasks. It only
starts by hand and needs an `ANTHROPIC_API_KEY` repository secret. The results are attached to
the run for three days, and anyone signed in to GitHub can download them. Use a separate key with
a low limit and delete it after the run.

### Safety

The agent reads text from public GitHub issues and can run shell commands, so a malicious issue
could try to turn it against you. `run_agent` starts it in a Docker container that sees only the
task's checkout, not your files, SSH keys or GitHub login. The container does have network
access and your API key, so use a key with a low spending limit.

`--no-sandbox` skips the container. Only use it inside a VM you can delete.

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
- With `--no-sandbox`, Claude Code loads your own settings and `CLAUDE.md`, which can change
  results.
- The sandbox has Python 3.12 and none of the projects' dependencies, so the agent often can't
  run their test suites before handing in a patch.
- Results depend on the model and the Claude Code version. Both are saved for each task in
  `results/runs.jsonl`.
