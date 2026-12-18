from agent_eval.select_tasks import sample_instances, trim


def rows():
    out = []
    for repo, count in (("django/django", 10), ("sympy/sympy", 3), ("psf/requests", 1)):
        for i in range(count):
            out.append({
                "instance_id": f"{repo.split('/')[1]}-{i}",
                "repo": repo,
                "difficulty": "<15 min fix" if i % 2 else "15 min - 1 hour",
                "base_commit": "abc",
                "problem_statement": "bug",
                "extra": "dropped",
            })
    return out


def test_sample_is_deterministic():
    assert sample_instances(rows(), 6, seed=1) == sample_instances(rows(), 6, seed=1)


def test_sample_spreads_across_repos():
    picked = sample_instances(rows(), 6, seed=0)
    repos = [r["repo"] for r in picked]
    assert repos.count("psf/requests") == 1
    assert repos.count("sympy/sympy") >= 2
    assert len(picked) == 6


def test_sample_never_exceeds_available():
    assert len(sample_instances(rows(), 100)) == 14


def test_difficulty_filter():
    picked = sample_instances(rows(), 100, difficulties={"<15 min fix"})
    assert picked and all(r["difficulty"] == "<15 min fix" for r in picked)


def test_trim_keeps_only_known_fields():
    assert "extra" not in trim(rows()[0])
