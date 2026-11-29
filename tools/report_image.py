"""Render an AddonCanary JSON report as a PNG for the README (headless Edge/Chrome screenshot).

    python tools/report_image.py examples/storypencil-1.2.0-with-recipe.json assets/report-storypencil.png

No packages needed: the report becomes a small HTML page, the browser takes the picture.
"""
import html
import json
import os
import shutil
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "src"))
from addoncanary import group, icon, note_for  # noqa: E402

BROWSERS = [
    r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
    r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
    r"C:\Program Files\Google\Chrome\Application\chrome.exe",
    "msedge", "google-chrome", "chromium", "chromium-browser",
]

CSS = """
body { margin: 0; background: #0d1117; font: 15px/1.45 -apple-system, 'Segoe UI', Helvetica, Arial, sans-serif; color: #e6edf3; }
.wrap { padding: 22px 26px 24px; width: 1180px; }
.cmd { font: 14px Consolas, 'Cascadia Mono', monospace; background: #161b22; border: 1px solid #30363d;
       border-radius: 8px; padding: 10px 14px; color: #8b949e; margin-bottom: 16px; }
.cmd b { color: #e6edf3; font-weight: normal; }
h1 { font-size: 22px; margin: 0 0 4px; }
.sub { color: #8b949e; margin-bottom: 14px; }
.cards { display: flex; gap: 12px; margin-bottom: 16px; }
.card { background: #161b22; border: 1px solid #30363d; border-radius: 8px; padding: 10px 16px; }
.card .n { font-size: 24px; font-weight: 600; }
.card.bad { border-color: #f85149; } .card.bad .n { color: #ff7b72; }
.card .l { color: #8b949e; font-size: 13px; }
table { border-collapse: collapse; width: 100%; }
th, td { border: 1px solid #30363d; padding: 6px 10px; text-align: left; vertical-align: top; }
th { background: #161b22; font-weight: 600; }
td code { font: 13px Consolas, monospace; }
td.d { color: #c9d1d9; font-size: 13px; }
.reg { color: #ff7b72; font-weight: 600; }
.foot { color: #8b949e; font-size: 13px; margin-top: 10px; }
"""


def page(rep, command):
    old, new = list(rep["versions"])
    s = rep["summary"]
    a = rep["addon"]
    pv = s["per_version"]
    rows = []
    for r in rep["operators"]:
        comp = r["compare"]
        comp_html = f'<span class="reg">{comp}</span>' if comp == "REGRESSION" else html.escape(comp)
        detail = note_for(r, new) if group(r[new]["status"]) != "ok" else ""
        rows.append(f"<tr><td><code>{html.escape(r['op'])}</code></td>"
                    f"<td>{icon(r[old]['status'])}</td><td>{icon(r[new]['status'])}</td>"
                    f"<td>{comp_html}</td><td class='d'>{html.escape(detail[:120])}</td></tr>")
    cards = [
        ("bad" if s["regressions"] else "", s["regressions"], f"regressions ({old} ✅ → {new} ❌/💥)"),
        ("", s["operators"], "operators run"),
        ("", f"{pv[old]['ok']} / {pv[new]['ok']}", f"✅ in {old} / {new}"),
        ("", s["broken_in_both"], "broken in both"),
    ]
    cards_html = "".join(f'<div class="card {c}"><div class="n">{n}</div><div class="l">{html.escape(l)}</div></div>'
                         for c, n, l in cards)
    return f"""<!doctype html><html><head><meta charset="utf-8"><style>{CSS}</style></head><body><div class="wrap">
<div class="cmd">&gt; <b>{html.escape(command)}</b></div>
<h1>{html.escape(a['name'] or a['id'])} {html.escape(a['version'] or '')}</h1>
<div class="sub">Blender <b>{html.escape(rep['versions'][old])}</b> vs <b>{html.escape(rep['versions'][new])}</b> ·
every operator executed in both versions · {html.escape(rep['tool'])}</div>
<div class="cards">{cards_html}</div>
<table><tr><th>Operator</th><th>{old}</th><th>{new}</th><th>Compare</th><th>What happened in {new}</th></tr>
{''.join(rows)}</table>
<div class="foot">✅ ran without errors · ❌ Python error · 💥 Blender crashed · ⚠️ not tested (reason in the report).
A load check (install, enable, poll) gives the same result in both versions.</div>
</div></body></html>"""


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    src, out = sys.argv[1], sys.argv[2]
    command = sys.argv[3] if len(sys.argv) > 3 else r"python src\addoncanary.py addons\storypencil-1.2.0.zip"
    rep = json.load(open(src, encoding="utf-8"))
    browser = next((b for b in BROWSERS if os.path.isfile(b) or shutil.which(b)), None)
    if not browser:
        sys.exit("error: no Edge/Chrome/Chromium found for the screenshot")
    height = 330 + 37 * len(rep["operators"])
    with tempfile.TemporaryDirectory() as tmp:
        page_path = os.path.join(tmp, "report.html")
        open(page_path, "w", encoding="utf-8").write(page(rep, command))
        os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
        subprocess.run([browser, "--headless", "--disable-gpu", "--hide-scrollbars", f"--user-data-dir={tmp}\\prof",
                        f"--window-size=1232,{height}", f"--screenshot={os.path.abspath(out)}",
                        "file:///" + page_path.replace("\\", "/")],
                       check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=60)
    print("image:", out)


if __name__ == "__main__":
    main()
