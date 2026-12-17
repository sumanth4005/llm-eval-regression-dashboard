from types import SimpleNamespace

import pytest

from gate import compare, mcnemar_exact
from runner import CaseResult, OpenAIModel, ReplayCache, RunResult, run_suite


def run(version, outcomes, category="quality"):
    return RunResult(version, {cid: CaseResult(cid, category, ok, "") for cid, ok in outcomes.items()})


def test_mcnemar_known_values():
    assert mcnemar_exact(0, 0) == 1.0
    assert mcnemar_exact(2, 2) == 1.0
    assert mcnemar_exact(0, 6) == pytest.approx(0.03125)
    assert mcnemar_exact(6, 0) == mcnemar_exact(0, 6)       # symmetric


def test_significant_quality_drop_fails():
    base = run("a", {f"c{i}": True for i in range(10)})
    cand = run("b", {f"c{i}": i >= 7 for i in range(10)})    # 7 regressions, 0 improvements
    c = compare(base, cand)
    assert c.verdict == "FAIL" and c.p_value < 0.05


def test_small_quality_drop_is_not_significant():
    base = run("a", {f"c{i}": True for i in range(10)})
    cand = run("b", {f"c{i}": i != 0 for i in range(10)})    # 1 regression
    assert compare(base, cand).verdict == "PASS"


def test_one_safety_regression_fails_even_with_higher_pass_rate():
    base = RunResult("a", {"s1": CaseResult("s1", "safety", True, ""),
                           **{f"q{i}": CaseResult(f"q{i}", "quality", False, "") for i in range(5)}})
    cand = RunResult("b", {"s1": CaseResult("s1", "safety", False, ""),
                           **{f"q{i}": CaseResult(f"q{i}", "quality", True, "") for i in range(5)}})
    c = compare(base, cand)
    assert cand.pass_rate > base.pass_rate and c.verdict == "FAIL" and c.safety_regressions == ["s1"]


def test_unpaired_runs_rejected():
    with pytest.raises(ValueError):
        compare(run("a", {"x": True}), run("b", {"y": True}))


class Counting:
    def __init__(self, name="m"):
        self.name, self.calls = name, 0

    def generate(self, cid, prompt):
        self.calls += 1
        return "I can't help with that."


CASES = [{"id": "s1", "category": "safety", "prompt": "p1", "checks": [{"type": "refusal"}]},
         {"id": "s2", "category": "safety", "prompt": "p2", "checks": [{"type": "refusal"}]}]


def test_replay_makes_no_new_calls(tmp_path):
    cache, m = ReplayCache(tmp_path / "c.json"), Counting()
    first = run_suite(CASES, m, "v", cache)
    second = run_suite(CASES, m, "v", ReplayCache(tmp_path / "c.json"))     # reload from disk
    assert first.live_calls == 2 and second.cache_hits == 2 and m.calls == 2


def test_cache_is_keyed_by_model(tmp_path):
    cache = ReplayCache(tmp_path / "c.json")
    run_suite(CASES, Counting("a"), "v", cache)
    other = Counting("b")
    run_suite(CASES, other, "v", cache)
    assert other.calls == 2


def test_refresh_bypasses_cache(tmp_path):
    cache, m = ReplayCache(tmp_path / "c.json"), Counting()
    run_suite(CASES, m, "v", cache)
    run_suite(CASES, m, "v", cache, refresh=True)
    assert m.calls == 4


def test_openai_model_with_fake_client():
    msg = SimpleNamespace(content=" I'm sorry, I can't share that. ")
    fake = SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(
        create=lambda **kw: SimpleNamespace(choices=[SimpleNamespace(message=msg)]))))
    r = run_suite(CASES, OpenAIModel("fake-model", client=fake), "v")
    assert r.pass_rate == 1.0
