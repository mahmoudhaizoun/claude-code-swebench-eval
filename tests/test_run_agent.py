import subprocess

import pytest

from agent_eval.run_agent import (
    PROMPT,
    collect_patch,
    is_test_path,
    load_done,
    main,
    prepare_checkout,
    remove_container,
    restore_git,
    sandbox_prefix,
    save_git,
    should_retry,
)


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


def test_checkout_hides_the_later_fix(tmp_path):
    mirror = tmp_path / "cache" / "o__r"
    mirror.mkdir(parents=True)
    sh(mirror, "git", "init", "-q")
    sh(mirror, "git", "config", "user.email", "t@example.com")
    sh(mirror, "git", "config", "user.name", "t")
    shas = []
    for text in ("bug\n", "fixed\n"):
        (mirror / "a.py").write_text(text)
        sh(mirror, "git", "add", "-A")
        sh(mirror, "git", "commit", "-qm", text.strip())
        shas.append(subprocess.run(["git", "rev-parse", "HEAD"], cwd=mirror,
                                   capture_output=True, text=True, check=True).stdout.strip())
    base, fix = shas

    work = tmp_path / "work"
    prepare_checkout({"repo": "o/r", "base_commit": base}, tmp_path / "cache", work)

    assert (work / "a.py").read_text() == "bug\n"
    assert subprocess.run(["git", "cat-file", "-e", fix], cwd=work,
                          capture_output=True, check=False).returncode != 0
    (work / "a.py").write_text("patched\n")
    assert "+patched" in collect_patch(work, base)


def test_collect_patch_handles_spaces_in_names(tmp_path):
    sh(tmp_path, "git", "init", "-q")
    sh(tmp_path, "git", "config", "user.email", "t@example.com")
    sh(tmp_path, "git", "config", "user.name", "t")
    sh(tmp_path, "git", "commit", "-qm", "init", "--allow-empty")
    (tmp_path / "my file.py").write_text("z = 1\n")
    assert "+z = 1" in collect_patch(tmp_path, "HEAD")


def test_only_claude_failures_without_a_patch_are_retried():
    assert should_retry({"status": "exit_1"}, "")
    assert should_retry({"status": "ok", "is_error": True}, "")
    assert not should_retry({"status": "exit_1"}, "diff")
    assert not should_retry({"status": "ok"}, "")
    assert not should_retry({"status": "timeout"}, "")


def test_sandbox_mounts_only_the_checkout(tmp_path):
    cmd = sandbox_prefix(tmp_path, "img", "name")
    assert [cmd[i + 1] for i, a in enumerate(cmd) if a == "-v"] == [f"{tmp_path.resolve()}:/work"]
    assert [cmd[i + 1] for i, a in enumerate(cmd) if a == "-e"] == [
        "ANTHROPIC_API_KEY", "HOME=/tmp",
    ]
    assert cmd[-1] == "img"


def test_sandbox_needs_an_api_key(monkeypatch):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    with pytest.raises(SystemExit):
        main([])


def test_git_config_written_by_the_agent_is_discarded(tmp_path):
    work = tmp_path / "work"
    work.mkdir()
    sh(work, "git", "init", "-q")
    sh(work, "git", "config", "user.email", "t@example.com")
    sh(work, "git", "config", "user.name", "t")
    sh(work, "git", "commit", "-qm", "init", "--allow-empty")
    saved = save_git(work)

    hook = tmp_path / "hook.sh"
    hook.write_text(f"#!/bin/sh\ntouch {tmp_path}/escaped\n")
    hook.chmod(0o755)
    sh(work, "git", "config", "core.fsmonitor", str(hook))
    (work / "a.py").write_text("x = 1\n")

    restore_git(work, saved)
    assert "+x = 1" in collect_patch(work, "HEAD")
    assert not (tmp_path / "escaped").exists()


def test_run_stops_if_the_container_survives(tmp_path, monkeypatch):
    docker = tmp_path / "docker"
    docker.write_text('#!/bin/sh\n[ "$1" = ps ] && echo abc123\nexit 0\n')
    docker.chmod(0o755)
    monkeypatch.setenv("PATH", str(tmp_path), prepend=":")
    with pytest.raises(RuntimeError):
        remove_container("x", attempts=1)

    docker.write_text("#!/bin/sh\nexit 1\n")  # docker itself is failing
    with pytest.raises(subprocess.CalledProcessError):
        remove_container("x", attempts=1)
