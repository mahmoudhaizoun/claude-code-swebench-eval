import subprocess

from agent_eval.run_agent import PROMPT, collect_patch, is_test_path, load_done


def sh(cwd, *args):
    subprocess.run(args, cwd=cwd, check=True, capture_output=True)


def test_is_test_path():
    assert is_test_path("tests/test_x.py")
    assert is_test_path("pkg/tests/unit.py")
    assert is_test_path("test_thing.py")
    assert is_test_path("src/conftest.py")
    assert not is_test_path("src/pkg/latest.py")
    assert not is_test_path("src/contest/core.py")


def test_collect_patch_excludes_tests(tmp_path):
    sh(tmp_path, "git", "init", "-q")
    sh(tmp_path, "git", "config", "user.email", "t@example.com")
    sh(tmp_path, "git", "config", "user.name", "t")
    (tmp_path / "app.py").write_text("x = 1\n")
    sh(tmp_path, "git", "add", "-A")
    sh(tmp_path, "git", "commit", "-qm", "init")
    base = subprocess.run(["git", "rev-parse", "HEAD"], cwd=tmp_path,
                          capture_output=True, text=True, check=True).stdout.strip()

    (tmp_path / "app.py").write_text("x = 2\n")
    (tmp_path / "tests").mkdir()
    (tmp_path / "tests" / "test_app.py").write_text("assert True\n")
    (tmp_path / "new_module.py").write_text("y = 3\n")

    patch = collect_patch(tmp_path, base)
    assert "+x = 2" in patch
    assert "new_module.py" in patch
    assert "test_app.py" not in patch


def test_collect_patch_empty_when_nothing_changed(tmp_path):
    sh(tmp_path, "git", "init", "-q")
    sh(tmp_path, "git", "config", "user.email", "t@example.com")
    sh(tmp_path, "git", "config", "user.name", "t")
    (tmp_path / "a.py").write_text("a\n")
    sh(tmp_path, "git", "add", "-A")
    sh(tmp_path, "git", "commit", "-qm", "init")
    assert collect_patch(tmp_path, "HEAD") == ""


def test_prompt_keeps_braces_in_issue_text():
    text = PROMPT.format(repo="o/r", problem_statement="dict {a: 1} breaks")
    assert "{a: 1}" in text


def test_load_done(tmp_path):
    p = tmp_path / "p.jsonl"
    assert load_done(p) == set()
    p.write_text('{"instance_id": "a"}\n{"instance_id": "b"}\n')
    assert load_done(p) == {"a", "b"}
