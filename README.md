# Claude Code on real GitHub bugs

![CI](https://github.com/mahmoudhaizoun/claude-code-swebench-eval/actions/workflows/ci.yml/badge.svg)

How often does an AI coding agent actually fix a real bug, and when it fails, why?

This repo runs [Claude Code](https://docs.anthropic.com/en/docs/claude-code) headless on a
sample of tasks from [SWE-bench Verified](https://www.swebench.com/) (real GitHub issues from
projects like django, sympy and scikit-learn, screened by humans), grades every patch with the
project's **own test suite** in Docker, and records a root cause for each failure.

## Method

1. **Sample.** `select_tasks` picks 20 tasks with a fixed seed, spread round-robin across
   repositories so no single project dominates.
2. **Run.** `run_agent` checks out each project at the issue's base commit, gives Claude Code
   only the issue text, and lets it read, edit and run code. Changes to test files are dropped
   from the patch, so the agent cannot "fix" a bug by editing the tests.
3. **Grade.** The official `swebench` harness applies each patch in a clean container and runs
   the hidden `FAIL_TO_PASS` and `PASS_TO_PASS` tests. A task counts as resolved only if the
   failing tests now pass and nothing that passed before breaks.
4. **Review.** Every failed task gets a manual review of the agent's patch against the
   reference fix, logged in [`annotations/failures.csv`](annotations/failures.csv) with a
   category and a one-line root cause.
5. **Report.** `summarize` writes [`results/RESULTS.md`](results/RESULTS.md): overall resolve
   rate, rates by repo and difficulty, failure categories, cost and turns per task.

## Results

_Not run yet. This section is filled in from `results/RESULTS.md` after the first full run;
every number here comes from that run._

## Failure categories used in review

| category | meaning |
|---|---|
| wrong location | patched a symptom or caller, not the code the issue is about |
| incomplete fix | fixed the reported case but missed a sibling case the tests cover |
| regression | fix works but breaks a previously passing test |
| misread issue | solved a different problem than the one described |
| no patch | ran out of time or turns, or made no code change |
| environment | failure caused by setup, not by the agent's reasoning |

## Run it yourself

Needs Python 3.10+, Docker (about 120 GB free disk for images), Claude Code installed and
signed in, and an x86_64 machine.

```bash
make install        # pip install -e ".[run,dev]"
make select N=20    # writes results/tasks.jsonl
make run            # runs Claude Code on each task; resumable
make grade          # official SWE-bench grading in Docker
make report         # writes results/RESULTS.md
```

Options: `python -m agent_eval.run_agent --model <id> --timeout 1800 --label <name>`.

## Repo layout

```
src/agent_eval/select_tasks.py   reproducible, repo-balanced sampling
src/agent_eval/run_agent.py      headless Claude Code runner, patch collection
src/agent_eval/summarize.py      grading report + annotations -> RESULTS.md
annotations/failures.csv         manual root-cause review of each failure
tests/                           unit tests (run in CI)
```

## Limits

- 20 tasks is a small sample: treat the rate as a rough estimate, not a leaderboard number.
- Claude Code's own default settings are used; results change with model and version, which
  are recorded per run.
