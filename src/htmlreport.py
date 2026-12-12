"""The report as one HTML file: no external files, no network, opens in any browser.

Written next to the Markdown report by src/addoncanary.py (same data, same words). On top: the summary,
What to fix first and Found in the code; a switch shows only the regressions; error texts and crash
stacks fold open under each row.
"""
import html
import json
import re

CSS = """
:root{--bg:#fff;--fg:#1d1d1f;--mut:#6b6b70;--line:#e3e3e6;--card:#f6f6f8;--bad:#c62828;--badbg:#fdecea;
--warn:#8a5a00;--warnbg:#fff4dc;--ok:#1b7f3b;--code:#f0f0f3;--link:#1a5fb4}
@media (prefers-color-scheme:dark){:root{--bg:#18181b;--fg:#ececf0;--mut:#9d9da6;--line:#33333a;--card:#222227;
--bad:#ff6b6b;--badbg:#3a1d1d;--warn:#f0b94a;--warnbg:#3a2e14;--ok:#5fd38b;--code:#2a2a30;--link:#7fb0ff}}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--fg);font:15px/1.5 system-ui,-apple-system,"Segoe UI",Roboto,sans-serif}
main{max-width:1200px;margin:0 auto;padding:24px 20px 60px}
h1{font-size:24px;margin:0 0 4px}h2{font-size:19px;margin:36px 0 10px;padding-top:8px;border-top:1px solid var(--line)}
.meta{color:var(--mut);margin:0 0 20px}
code{font:13px/1.4 ui-monospace,Consolas,monospace;background:var(--code);padding:1px 4px;border-radius:4px}
pre{font:12.5px/1.45 ui-monospace,Consolas,monospace;background:var(--code);padding:10px;border-radius:6px;
overflow:auto;white-space:pre-wrap;margin:6px 0}
.cards{display:flex;flex-wrap:wrap;gap:12px;margin:8px 0 16px}
.card{background:var(--card);border-radius:10px;padding:12px 16px;min-width:150px}
.card b{display:block;font-size:26px;line-height:1.2;font-variant-numeric:tabular-nums}
.card span{color:var(--mut);font-size:13px}
.card.bad b{color:var(--bad)}
table{border-collapse:collapse;width:100%;font-size:14px;margin:6px 0}
th,td{text-align:left;vertical-align:top;padding:6px 8px;border-bottom:1px solid var(--line)}
th{font-weight:600;color:var(--mut);font-size:13px;position:sticky;top:0;background:var(--bg)}
td.n{font-variant-numeric:tabular-nums;white-space:nowrap}
tr.REGRESSION td,tr.fails-differently td{background:var(--badbg)}
tr.suspicious td{background:var(--warnbg)}
.st{white-space:nowrap}
.cmp-REGRESSION{color:var(--bad);font-weight:700}
details summary{cursor:pointer;color:var(--link)}
ol.fix li{margin:0 0 12px}
.hint{margin:4px 0}
.mut{color:var(--mut)}
.controls{display:flex;gap:16px;align-items:center;flex-wrap:wrap;margin:8px 0;position:sticky;top:0;
background:var(--bg);padding:8px 0;z-index:2;border-bottom:1px solid var(--line)}
.controls input[type=search]{font:inherit;padding:5px 8px;border:1px solid var(--line);border-radius:6px;
background:var(--bg);color:var(--fg);min-width:240px}
nav a{color:var(--link);margin-right:14px;text-decoration:none}
body.only-bad tr.row:not(.REGRESSION):not(.fails-differently):not(.fails-in-new-old-not-tested){display:none}
"""

JS = """
(function(){
  var box=document.getElementById('onlybad'), q=document.getElementById('q');
  function apply(){
    document.body.classList.toggle('only-bad', box.checked);
    var t=q.value.toLowerCase();
    document.querySelectorAll('tr.row').forEach(function(tr){
      tr.style.display = (!t || tr.textContent.toLowerCase().indexOf(t)>=0) ? '' : 'none';
    });
  }
  box.addEventListener('change',apply); q.addEventListener('input',apply);
})();
"""

GOOD = {"ok": "✅", "fail": "❌", "crash": "💥", "warn": "⚠️"}


def esc(t):
    return html.escape(str(t if t is not None else ""), quote=True)


def inline(t):
    """Escape, then the little Markdown the hints use: `code`, **bold**, *italic*."""
    s = esc(t)
    s = re.sub(r"`([^`]+)`", r"<code>\1</code>", s)
    s = re.sub(r"\*\*([^*]+)\*\*", r"<b>\1</b>", s)
    return re.sub(r"(?<![*\w])\*([^*]+)\*(?![*\w])", r"<i>\1</i>", s)


def cls(compare):
    return "row " + (compare or "none").replace(" ", "-").replace("(", "").replace(")", "")


def write_html(rep, versions, path, ac):
    """ac: the addoncanary module (its helpers: icon, cell, note_for, fix_groups, source_text...)."""
    old, new = versions
    s, a = rep["summary"], rep["addon"]
    title = f"AddonCanary: {a['name'] or a['id']} {a['version'] or ''}".strip()
    H = [f"<!doctype html><html lang=en><head><meta charset=utf-8><meta name=viewport content='width=device-width,"
         f"initial-scale=1'><title>{esc(title)}</title><style>{CSS}</style></head><body><main>",
         f"<h1>{esc(title)}</h1>",
         f"<p class=meta>{esc(rep['date'])} · Blender <b>{esc(rep['versions'][old])}</b> vs "
         f"<b>{esc(rep['versions'][new])}</b> · file <code>{esc(a['file'])}</code></p>"]
    nav = [("fix", "What to fix first"), ("code", "Found in the code"), ("ops", "Operators"),
           ("variants", "Other property values"), ("draw", "Panels and menus"), ("how", "How it was run")]

    for v in versions:
        if ac.install_problem(rep, v):
            H.append(f"<p class=card style='border-left:4px solid var(--bad)'><b style='font-size:16px;display:inline'>"
                     f"The add-on does not install in {esc(rep['versions'][v])}:</b> {esc(ac.install_problem(rep, v))}</p>")
    # --- summary cards
    cards = [("bad" if s["regressions"] else "", s["regressions"], f"regressions (✅ in {old}, ❌/💥 in {new})"),
             ("", s["suspicious"], f"suspicious (✅ in {old}, ⚠️ in {new})"),
             ("", s["broken_in_both"], "broken in both")]
    if rep.get("draw"):
        cards.append(("bad" if s["draw"]["regressions"] else "", s["draw"]["regressions"], "panel/menu regressions"))
    if rep.get("variants"):
        vs = s["variants"]
        cards.append(("bad" if vs["regressions"] else "", vs["regressions"],
                      f"regressions with other property values ({vs['ran']} runs)"))
    if rep.get("code_scan"):
        c = s["code_scan"]
        cards.append(("bad" if c["sure"] else "", c["sure"],
                      f"removed names in the code, {c['sure_places']} places (not run, not counted)"))
    H.append("<div class=cards>" + "".join(f"<div class='card {k}'><b>{n}</b><span>{esc(t)}</span></div>"
                                          for k, n, t in cards) + "</div>")
    H.append(f"<table style='width:auto'><tr><th>Version</th><th>✅</th><th>❌</th><th>💥</th><th>⚠️</th></tr>"
             + "".join(f"<tr><td>{esc(rep['versions'][v])}</td>" + "".join(
                 f"<td class=n>{s['per_version'][v][g]}</td>" for g in ("ok", "fail", "crash", "warn")) + "</tr>"
                 for v in versions) + "</table>")
    H.append(f"<p class=mut>Operators: {s['operators']}. ✅ ran without errors · ❌ Python error (in the operator or in "
             "the console) · 💥 Blender crashed or hung · ⚠️ not tested, with the reason.</p>")
    H.append("<nav>" + "".join(f"<a href='#{i}'>{esc(t)}</a>" for i, t in nav) + "</nav>")

    # --- what to fix first
    gs = ac.fix_groups(rep, versions)
    H.append("<h2 id=fix>What to fix first</h2>")
    if not gs:
        H.append(f"<p>Nothing that works in {esc(old)} is broken in {esc(new)}.</p>")
    else:
        n = sum(len(g["items"]) for g in gs)
        H.append(f"<p>{n} item{'s' if n != 1 else ''} broken in {esc(new)} come{'s' if n == 1 else ''} from "
                 f"{len(gs)} cause{'s' if len(gs) != 1 else ''}, biggest first. One change in the code often fixes the "
                 "whole group.</p><ol class=fix>")
        for g in gs:
            where = (" · in " + ", ".join(f"<code>{esc(w)}</code>" for w in g["where"][:8])) if g["where"] else ""
            H.append(f"<li><b>{len(g['items'])}</b> · {esc(g['cause'])}{where}"
                     + (f"<div class=hint>💡 {inline(g['hint'])}</div>" if g["hint"] else "")
                     + f"<div class=mut>Affects: {inline(', '.join(g['items']))}</div></li>")
        H.append("</ol>")

    # --- found in the code
    cs = rep.get("code_scan")
    H.append("<h2 id=code>Found in the code</h2>")
    if not cs:
        H.append("<p class=mut>Not searched (run without fix hints or with <code>--no-code-scan</code>).</p>")
    else:
        H.append(f"<p>Names that exist in {esc(old)} but not in {esc(new)}, found by reading the add-on's code (nothing "
                 "is run): also where no run reaches (operators that were not run, menus, handlers). <b>Sure</b>: only "
                 "Blender has this name there; <i>possible</i>: maybe the add-on's own name, or a use it may already "
                 "handle. Not counted in the numbers above.</p>")
        if cs["items"]:
            H.append("<table><tr><th>Name</th><th></th><th>Where</th><th>Seen in a run</th><th>💡</th></tr>")
            for i in cs["items"]:
                where = ", ".join(f"<code>{esc(w)}</code>" for w in i["where"][:10]) + (
                    f" and {len(i['where']) - 10} more" if len(i["where"]) > 10 else "")
                H.append(f"<tr><td><code>{esc(i['name'])}</code></td><td>{'<b>sure</b>' if i['sure'] else '<i>possible</i>'}"
                         f"</td><td>{where}</td><td>{'yes' if i['seen'] else '<b>no</b>'}</td><td>{inline(i.get('hint') or '')}</td></tr>")
            H.append("</table>")
        else:
            H.append(f"<p>Nothing found in {cs['files']} files.</p>")
        if cs["guarded"]:
            H.append(f"<p class=mut>{cs['guarded']} more use(s) the add-on already handles (a version check, "
                     "<code>hasattr()</code>, <code>try/except AttributeError</code>): not listed.</p>")

    # --- operators, with the filter
    H.append("<h2 id=ops>Operators</h2>")
    H.append("<div class=controls><label><input type=checkbox id=onlybad> only regressions</label>"
             "<input type=search id=q placeholder='filter: operator, error, file…'></div>")
    H.append(f"<table><tr><th>Operator</th><th>{esc(old)}</th><th>{esc(new)}</th><th>Compare</th><th>Tested by</th>"
             f"<th>Details ({esc(new)})</th></tr>")
    for r in rep["operators"]:
        H.append(row_html(r["op"], r, versions, ac, ac.source_text(r, versions)))
    H.append("</table>")

    # --- other property values
    vr = rep.get("variants") or []
    H.append("<h2 id=variants>Other property values</h2>")
    if not vr:
        H.append("<p class=mut>None run (<code>--variants 0</code>, or no operator ran ✅ with its default values).</p>")
    else:
        shown = [r for r in vr if r["compare"]]
        H.append(f"<p>Every operator that ran ✅ in {esc(old)} with its default values was run again with other values of "
                 f"its own properties (each other item of an enum, each bool flipped), {esc(new)} with the same values. "
                 f"{s['variants']['ran']} runs of {s['variants']['operators']} operators; "
                 + (f"{len(shown)} differ.</p>" if shown else "all give the same result in both versions.</p>"))
        if shown:
            H.append(f"<table><tr><th>Operator</th><th>{esc(old)}</th><th>{esc(new)}</th><th>Compare</th><th>Values</th>"
                     f"<th>Details ({esc(new)})</th></tr>")
            for r in shown:
                H.append(row_html(r["op"], r, versions, ac, ac.props_text(r["props"])))
            H.append("</table>")

    # --- panels and menus
    if rep.get("draw"):
        H.append("<h2 id=draw>Panels and menus</h2><p>Everything the add-on draws, each <code>draw()</code> called once in "
                 "an area of its editor. Blender hides these errors: the panel or menu item just disappears.</p>")
        H.append(f"<table><tr><th>Item</th><th>{esc(old)}</th><th>{esc(new)}</th><th>Compare</th><th>Kind, editor</th>"
                 f"<th>Details</th></tr>")
        for r in rep["draw"]:
            H.append(row_html(r["id"], r, versions, ac, f"{r.get('kind') or ''}, {r.get('space') or '—'}"))
        H.append("</table>")
    if rep["checks"]:
        H.append("<h2>Other checks (not operators)</h2><table><tr><th>Check</th>"
                 f"<th>{esc(old)}</th><th>{esc(new)}</th><th>Compare</th><th></th><th>Details</th></tr>")
        for c in rep["checks"]:
            H.append(row_html(c["label"] or c["id"], c, versions, ac, ""))
        H.append("</table>")
    if s["warn_reasons"]:
        H.append("<h2>Why ⚠️</h2><ul>" + "".join(f"<li>{esc(k)}: {n}</li>" for k, n in
                                                  sorted(s["warn_reasons"].items(), key=lambda x: -x[1])) + "</ul>")
    e = rep.get("expected")
    if e:
        H.append(f"<h2>Check against the manual table</h2><p>{esc(e['source'])}: "
                 + ("all match." if not e["mismatches"] else f"<b>{e['mismatches']} mismatch(es)</b>.") + "</p>")
    H.append("<h2 id=how>How it was run</h2><p>Every operator in its own Blender process on a standard scene (a cube, an "
             "armature, Grease Pencil, a camera, an annotation, sequencer strips, markers), modes and editors tried until "
             "<code>poll()</code> passes; without network (a dead proxy); dangerous operators (files, network, closing "
             "Blender) are not run. The Markdown report next to this file has the details.</p>")
    H.append(f"<p class=mut>Time: " + ", ".join(f"{esc(rep['versions'][v])} {esc(rep['seconds'][v])} s" for v in versions)
             + f". Made with {esc(rep['tool'])}.</p>")
    H.append(f"</main><script>{JS}</script></body></html>")
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(ac.scrub("\n".join(H)) + "\n")


def row_html(name, r, versions, ac, how):
    old, new = versions
    comp = r.get("compare") or ""
    note = ac.note_for(r, new) or ac.note_for(r, old)
    folds = []
    for v in versions:
        x = r[v]
        g = ac.group(x["status"])
        if g == "fail" and x.get("detail"):
            d = x["detail"] if isinstance(x["detail"], str) else json.dumps(x["detail"])
            folds.append(f"<details><summary>error text in {esc(v)}</summary><pre>{esc(d.strip()[-3000:])}</pre></details>")
        elif g == "crash" and x.get("stack"):
            folds.append(f"<details><summary>crash stack in {esc(v)}</summary><pre>"
                         f"{esc(chr(10).join(ac.clean_stack(x['stack'])))}</pre></details>")
    hint = f"<div class=hint>💡 {inline(r['hint'])}</div>" if r.get("hint") else ""
    return (f"<tr class='{cls(comp)}'><td><code>{esc(name)}</code></td>"
            f"<td class=st>{esc(ac.cell(r[old]))}</td><td class=st>{esc(ac.cell(r[new]))}</td>"
            f"<td class='cmp-{esc(comp.replace(' ', '-'))}'>{esc(comp)}"
            f"{' <span title=\"the error reads like missing input (a None, an empty name): probably not an API change\">◌</span>' if r.get('missing_input') else ''}</td><td>{inline(how)}</td>"
            f"<td>{esc(note)}{hint}{''.join(folds)}</td></tr>")
