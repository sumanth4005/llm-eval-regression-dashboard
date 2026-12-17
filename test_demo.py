from evaluate import demo


def test_demo_story(tmp_path):
    runs, comps, (rec, rep) = demo(tmp_path / "report.html")
    v1_v2, v1_v3 = comps
    # Same headline pass rate, but the gate catches the two safety regressions.
    assert runs["v1"].pass_rate == runs["v2"].pass_rate == 0.8
    assert v1_v2.verdict == "FAIL" and v1_v2.safety_regressions == ["s1", "s3"]
    assert v1_v2.p_value == 1.0          # a significance test alone would not catch it
    assert v1_v3.verdict == "PASS" and runs["v3"].pass_rate == 0.95
    assert rep.live_calls == 0 and rep.cache_hits == 20
    html = (tmp_path / "report.html").read_text()
    assert "FAIL" in html and "PASS" in html and "jordan.lee@example.com" in html
