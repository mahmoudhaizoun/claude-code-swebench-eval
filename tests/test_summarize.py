from agent_eval.summarize import build_markdown, cell, outcome_by_instance

TASKS = [
    {"instance_id": "a", "repo": "r/one", "difficulty": "easy"},
    {"instance_id": "b", "repo": "r/one", "difficulty": "hard"},
    {"instance_id": "c", "repo": "r/two", "difficulty": "easy"},
    {"instance_id": "d", "repo": "r/two", "difficulty": "hard"},
]
REPORT = {
    "resolved_ids": ["a", "c"],
    "unresolved_ids": ["b"],
    "empty_patch_ids": ["d"],
    "error_ids": [],
}
RUNS = [
    {"instance_id": "a", "total_cost_usd": 0.5, "num_turns": 10, "wall_seconds": 120},
    {"instance_id": "b", "total_cost_usd": 1.5, "num_turns": 30, "wall_seconds": 240},
]
NOTES = {"b": {"instance_id": "b", "category": "wrong location", "root_cause": "patched caller"}}


def test_outcome_mapping():
    assert outcome_by_instance(REPORT) == {
        "a": "resolved", "c": "resolved", "b": "tests failed", "d": "empty patch",
    }


def test_markdown_headline_and_tables():
    md = build_markdown(TASKS, REPORT, RUNS, NOTES)
    assert "**Resolved: 2 / 4 (50%)**" in md
    assert "Total cost: $2.00" in md
    assert "| r/one | 1 | 2 | 50% |" in md
    assert "| wrong location | 1 |" in md
    assert "| unlabelled | 1 |" in md
    assert "| b | r/one | hard | tests failed | 30 | $1.50 | patched caller |" in md


def test_markdown_handles_empty_inputs():
    md = build_markdown([], {}, [], {})
    assert "Resolved: 0 / 0 (n/a)" in md


def test_cell_escapes_table_characters():
    assert cell("uses a | b\nnot a or b") == "uses a \\| b not a or b"
