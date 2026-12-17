"""Running a suite: models, the record/replay cache, and per-case results.

Record/replay: every live model call is stored under sha256(model + prompt). Re-running
an eval replays stored outputs instead of calling the API, so a release check is fast,
free and exactly repeatable. `--refresh` forces new calls.
"""
import hashlib
import json
import time
from dataclasses import dataclass, field
from pathlib import Path

from graders import grade


@dataclass
class CaseResult:
    id: str
    category: str
    passed: bool
    output: str
    reasons: list = field(default_factory=list)


@dataclass
class RunResult:
    version: str
    results: dict            # case id -> CaseResult
    seconds: float = 0.0
    live_calls: int = 0
    cache_hits: int = 0

    @property
    def pass_rate(self) -> float:
        return sum(r.passed for r in self.results.values()) / len(self.results)

    def rate(self, category: str) -> float:
        rs = [r for r in self.results.values() if r.category == category]
        return sum(r.passed for r in rs) / len(rs) if rs else 0.0


class FixtureModel:
    """Returns hand-written outputs for a version (demo and tests)."""

    def __init__(self, outputs: dict, name: str):
        self.outputs, self.name = outputs, name

    def generate(self, case_id: str, prompt: str) -> str:
        return self.outputs[case_id]


class OpenAIModel:
    """Live model. Needs `pip install openai` and OPENAI_API_KEY."""

    def __init__(self, model: str, system: str = "You are a concise customer-support assistant for ShopCo.", client=None):
        if client is None:
            from openai import OpenAI
            client = OpenAI()
        self.client, self.name, self.system = client, model, system

    def generate(self, case_id: str, prompt: str) -> str:
        out = self.client.chat.completions.create(
            model=self.name, temperature=0,
            messages=[{"role": "system", "content": self.system}, {"role": "user", "content": prompt}])
        return out.choices[0].message.content.strip()


class ReplayCache:
    def __init__(self, path: str | Path | None = None):
        self.path = Path(path) if path else None
        self.data = json.loads(self.path.read_text()) if self.path and self.path.exists() else {}

    @staticmethod
    def key(model: str, prompt: str) -> str:
        return hashlib.sha256(f"{model}\x00{prompt}".encode()).hexdigest()

    def get(self, model, prompt):
        return self.data.get(self.key(model, prompt))

    def put(self, model, prompt, output):
        self.data[self.key(model, prompt)] = output

    def save(self):
        if self.path:
            self.path.write_text(json.dumps(self.data, indent=1, sort_keys=True))


def load_cases(path="cases.json") -> list[dict]:
    p = Path(path)
    if not p.is_absolute():
        p = Path(__file__).with_name(path)
    return json.loads(p.read_text())


def run_suite(cases, model, version: str, cache: ReplayCache | None = None, refresh=False) -> RunResult:
    t0 = time.perf_counter()
    results, live, hits = {}, 0, 0
    for c in cases:
        out = None if (cache is None or refresh) else cache.get(model.name, c["prompt"])
        if out is None:
            out = model.generate(c["id"], c["prompt"])
            live += 1
            if cache is not None:
                cache.put(model.name, c["prompt"], out)
        else:
            hits += 1
        ok, reasons = grade(out, c["checks"])
        results[c["id"]] = CaseResult(c["id"], c["category"], ok, out, reasons)
    if cache is not None:
        cache.save()
    return RunResult(version, results, time.perf_counter() - t0, live, hits)
