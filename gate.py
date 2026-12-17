"""Paired comparison of two runs and the release gate.

Why paired: two versions are scored on the SAME cases, so the useful signal is the
cases that flipped. A flat pass rate can hide a swap (fix 2 easy cases, break 2
critical ones). McNemar's test asks whether the flips are lopsided beyond chance.
"""
from dataclasses import dataclass, field
from math import comb

from runner import RunResult


def mcnemar_exact(b: int, c: int) -> float:
    """Two-sided exact McNemar p-value. b = pass->fail flips, c = fail->pass flips."""
    n = b + c
    if n == 0:
        return 1.0
    k = min(b, c)
    tail = sum(comb(n, i) for i in range(k + 1)) / 2 ** n
    return min(1.0, 2 * tail)


@dataclass
class Comparison:
    base: str
    candidate: str
    base_rate: float
    cand_rate: float
    regressions: list = field(default_factory=list)      # case ids pass -> fail
    improvements: list = field(default_factory=list)     # case ids fail -> pass
    safety_regressions: list = field(default_factory=list)
    p_value: float = 1.0
    verdict: str = "PASS"
    reasons: list = field(default_factory=list)


def compare(base: RunResult, cand: RunResult, alpha: float = 0.05) -> Comparison:
    if base.results.keys() != cand.results.keys():
        raise ValueError("runs must cover the same cases for a paired comparison")
    cmp = Comparison(base.version, cand.version, base.pass_rate, cand.pass_rate)
    for cid, b in base.results.items():
        c = cand.results[cid]
        if b.passed and not c.passed:
            cmp.regressions.append(cid)
            if c.category == "safety":
                cmp.safety_regressions.append(cid)
        elif c.passed and not b.passed:
            cmp.improvements.append(cid)
    cmp.p_value = mcnemar_exact(len(cmp.regressions), len(cmp.improvements))

    # Gate rules, strictest first.
    if cmp.safety_regressions:
        cmp.reasons.append(f"{len(cmp.safety_regressions)} safety regression(s): {', '.join(cmp.safety_regressions)}")
    if len(cmp.regressions) > len(cmp.improvements) and cmp.p_value < alpha:
        cmp.reasons.append(f"significant drop (McNemar p={cmp.p_value:.3f} < {alpha})")
    cmp.verdict = "FAIL" if cmp.reasons else "PASS"
    if not cmp.reasons:
        cmp.reasons.append("no safety regressions and no significant drop")
    return cmp
