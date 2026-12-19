"""Checks the parts of swebench that the Makefile relies on. Skipped if it is not installed."""

import json
import subprocess
import sys

import pytest

pytest.importorskip("swebench")


def test_grading_options_exist():
    out = subprocess.run(
        [sys.executable, "-m", "swebench.harness.run_evaluation", "--help"],
        check=True, capture_output=True, text=True,
    ).stdout
    for option in ("--dataset_name", "--predictions_path", "--instance_ids", "--max_workers",
                   "--run_id", "--report_dir"):
        assert option in out


def test_report_is_written_where_make_report_reads_it(tmp_path):
    from swebench.harness.reporting import make_run_report

    from agent_eval.summarize import outcome_by_instance

    pred = {"instance_id": "a", "model_name_or_path": "claude-code", "model_patch": ""}
    make_run_report({"a": pred}, [{"instance_id": "a"}], "run1", report_dir=str(tmp_path))
    report = json.loads((tmp_path / "claude-code.run1.json").read_text())
    assert outcome_by_instance(report) == {"a": "empty patch"}
