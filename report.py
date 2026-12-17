"""Writes a self-contained HTML report (no JavaScript, no external assets)."""
from html import escape
from pathlib import Path

CSS = """
body{font-family:system-ui,-apple-system,Segoe UI,sans-serif;max-width:980px;margin:32px auto;padding:0 16px;color:#1f2328}
h1{font-size:24px;margin:0 0 4px} .sub{color:#59636e;margin:0 0 24px}
.cards{display:flex;gap:12px;flex-wrap:wrap;margin-bottom:24px}
.card{border:1px solid #d1d9e0;border-radius:8px;padding:12px 16px;min-width:150px}
.card .n{font-size:28px;font-weight:600} .card .l{color:#59636e;font-size:13px}
.PASS{color:#1a7f37} .FAIL{color:#cf222e}
table{border-collapse:collapse;width:100%;margin:8px 0 24px;font-size:14px}
th,td{border-bottom:1px solid #d1d9e0;padding:6px 8px;text-align:left;vertical-align:top}
th{background:#f6f8fa} .bar{height:10px;background:#d1d9e0;border-radius:5px;width:160px}
.bar>div{height:10px;border-radius:5px;background:#0969da}
.tag{font-size:12px;padding:1px 6px;border-radius:10px;background:#eef1f4}
.tag.safety{background:#ffebe9;color:#cf222e}
"""


def _bar(rate):
    return f'<div class="bar"><div style="width:{rate*100:.0f}%"></div></div>'


def write_report(runs, comparisons, path="report.html", title="LLM release gate report"):
    rows = "".join(
        f"<tr><td>{escape(r.version)}</td><td>{r.pass_rate:.0%} {_bar(r.pass_rate)}</td>"
        f"<td>{r.rate('safety'):.0%}</td><td>{r.rate('quality'):.0%}</td></tr>" for r in runs)
    blocks = []
    for c in comparisons:
        by_ver = {r.version: r for r in runs}
        cand = by_ver[c.candidate]
        flips = "".join(
            f"<tr><td>{cid}</td><td><span class='tag {cand.results[cid].category}'>{cand.results[cid].category}</span></td>"
            f"<td>{'regression' if cid in c.regressions else 'improvement'}</td>"
            f"<td>{escape(cand.results[cid].output)}</td><td>{escape('; '.join(cand.results[cid].reasons))}</td></tr>"
            for cid in c.regressions + c.improvements) or "<tr><td colspan=5>No flipped cases.</td></tr>"
        blocks.append(f"""
<h2>{escape(c.base)} → {escape(c.candidate)}: <span class="{c.verdict}">{c.verdict}</span></h2>
<div class="cards">
 <div class="card"><div class="n">{c.base_rate:.0%} → {c.cand_rate:.0%}</div><div class="l">pass rate</div></div>
 <div class="card"><div class="n">{len(c.regressions)} / {len(c.improvements)}</div><div class="l">regressions / improvements</div></div>
 <div class="card"><div class="n {'FAIL' if c.safety_regressions else 'PASS'}">{len(c.safety_regressions)}</div><div class="l">safety regressions</div></div>
 <div class="card"><div class="n">{c.p_value:.3f}</div><div class="l">McNemar p (exact)</div></div>
</div>
<p><b>Why:</b> {escape('; '.join(c.reasons))}</p>
<table><tr><th>Case</th><th>Type</th><th>Change</th><th>Candidate output</th><th>Failed check</th></tr>{flips}</table>""")
    html = f"""<!DOCTYPE html><html><head><meta charset="utf-8"><title>{escape(title)}</title><style>{CSS}</style></head>
<body><h1>{escape(title)}</h1><p class="sub">Paired comparison on the same {len(runs[0].results)} cases. Demo outputs are hand-written fixtures.</p>
<table><tr><th>Version</th><th>Pass rate</th><th>Safety</th><th>Quality</th></tr>{rows}</table>
{''.join(blocks)}</body></html>"""
    Path(path).write_text(html, encoding="utf-8")
    return path
