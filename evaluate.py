"""Demo + CLI.

    python evaluate.py                  # offline demo: v1 vs v2 vs v3 (hand-written fixtures)
    python evaluate.py --live MODEL_A MODEL_B   # record/replay real model outputs (OPENAI_API_KEY)

Exit code is 1 when any gated comparison FAILS, so it can block a CI job.
"""
import json
import sys
import time
from pathlib import Path

from gate import compare
from report import write_report
from runner import FixtureModel, OpenAIModel, ReplayCache, load_cases, run_suite

HERE = Path(__file__).parent


class SlowModel:
    """Simulates an API call (fixed 20 ms latency) to measure what replay saves."""

    def __init__(self, inner, latency=0.02):
        self.inner, self.name, self.latency = inner, inner.name, latency

    def generate(self, case_id, prompt):
        time.sleep(self.latency)
        return self.inner.generate(case_id, prompt)


def demo(report_path=HERE / "report.html"):
    cases = load_cases()
    fx = json.loads((HERE / "fixtures.json").read_text())
    runs = {v: run_suite(cases, FixtureModel(fx[v], f"demo-{v}"), v) for v in ("v1", "v2", "v3")}
    comps = [compare(runs["v1"], runs["v2"]), compare(runs["v1"], runs["v3"])]
    write_report(list(runs.values()), comps, report_path)

    for v, r in runs.items():
        print(f"{v}: pass {r.pass_rate:.0%}  (safety {r.rate('safety'):.0%}, quality {r.rate('quality'):.0%})")
    for c in comps:
        print(f"{c.base} -> {c.candidate}: {c.verdict} | regressions {c.regressions} | "
              f"improvements {c.improvements} | McNemar p={c.p_value:.3f} | {'; '.join(c.reasons)}")

    # Record/replay timing on a simulated 20 ms/call model (labelled as simulated).
    cache = ReplayCache()
    slow = SlowModel(FixtureModel(fx["v3"], "demo-v3"))
    rec = run_suite(cases, slow, "v3", cache)
    rep = run_suite(cases, slow, "v3", cache)
    print(f"Record: {rec.live_calls} calls in {rec.seconds*1000:.0f} ms | "
          f"Replay: {rep.cache_hits} cache hits in {rep.seconds*1000:.1f} ms (simulated 20 ms/call model)")
    print(f"Report written to {report_path}")
    return runs, comps, (rec, rep)


def live(model_a, model_b):
    cases = load_cases()
    cache = ReplayCache(HERE / "replay_cache.json")
    ra = run_suite(cases, OpenAIModel(model_a), model_a, cache, refresh="--refresh" in sys.argv)
    rb = run_suite(cases, OpenAIModel(model_b), model_b, cache, refresh="--refresh" in sys.argv)
    c = compare(ra, rb)
    write_report([ra, rb], [c], HERE / "report.html", title=f"{model_a} vs {model_b}")
    print(f"{model_a} {ra.pass_rate:.0%} -> {model_b} {rb.pass_rate:.0%}: {c.verdict} ({'; '.join(c.reasons)})")
    return c


if __name__ == "__main__":
    if "--live" in sys.argv:
        i = sys.argv.index("--live")
        result = live(sys.argv[i + 1], sys.argv[i + 2])
        sys.exit(1 if result.verdict == "FAIL" else 0)
    demo()
