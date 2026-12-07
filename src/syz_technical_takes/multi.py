"""Multi-security Technical Takes: a cover with the summary, one page per security, a disclaimer.

Built on the single-instrument renderer (`render.py`): the same fonts, hero motif, logo,
palette, chart 1 (price / stochastic / relative strength), chart 2 (breakout & momentum
signals), the mechanical signals comment and the disclaimer. Only the page assembly is new.

Layout (A4, 186 x 273 mm page box):
  page 1        hero, MULTI-SECURITY REVIEW strip, navy summary box with verdict chips,
                SECURITIES IN THIS ISSUE table (sparkline, verdict + page, trend, relative
                strength vignette from the 63-day slope, mechanical signals badge)
  pages 2..n+1  navy verdict box (two paragraphs, max 3 lines each, levels row), chart 1,
                grey BREAKOUT & MOMENTUM SIGNALS box, chart 2
  last page     disclaimer only, with the data-as-of source line

The config is a dict (see `multi_config_example` in the CLI's `multi-schema`); every
number printed comes from each security's workbook.
"""
from __future__ import annotations

import base64
import datetime as dt
import html as _html
import math
from pathlib import Path

from . import render as R

CHART1_MM = 92.0     # price + stochastic + RS
CHART2_MM = 76.0     # signals chart
MAX_PARA_LINES = 3


def _sparkline(xlsx, out_png):
    """12-month close (navy) with the 200-day MA (red), 34 x 9 mm, no axes."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    d = R.load(xlsx, years=1)
    c, ma = d["c"], d["ma200"]
    MM = 1 / 25.4
    fig = plt.figure(figsize=(34 * MM, 9 * MM), dpi=300)
    ax = fig.add_axes([0, 0.04, 1, 0.92])
    ax.axis("off")
    ax.plot(range(len(c)), c, color="#202945", lw=0.7)
    xs = [i for i, v in enumerate(ma) if v is not None]
    ax.plot(xs, [ma[i] for i in xs], color="#d81f2a", lw=0.6)
    ax.plot([len(c) - 1], [c[-1]], marker="o", ms=1.6, color="#FF6C0E")
    fig.savefig(out_png, dpi=300, transparent=True)
    plt.close(fig)
    return out_png


def rs_slope_63(xlsx):
    """Annualised log-linear slope of close/benchmark over 63 bars (None without a benchmark)."""
    d = R.load(xlsx, years=1)
    rs = [v for v in (d.get("rs") or []) if v]
    if len(rs) < 63:
        return None
    y = [math.log(v) for v in rs[-63:]]
    mx, my = 31.0, sum(y) / 63
    return sum((i - mx) * (b - my) for i, b in enumerate(y)) / sum((i - mx) ** 2 for i in range(63)) * 252


MULTI_CSS = """
.cover .vbox{margin-top:3mm}
.chips{display:flex;gap:2.5mm;margin-top:1mm}
.chip{font-weight:800;font-size:7.2pt;letter-spacing:.08em;color:#fff;border-radius:9mm;padding:.8mm 3.2mm}
.tbl-ttl{font-weight:800;font-size:7.6pt;letter-spacing:.20em;color:var(--orange);margin:4mm 0 1.6mm}
.thead,.row{display:grid;grid-template-columns:62mm 24mm 50mm 27mm 23mm;align-items:center}
.thead{font-weight:800;font-size:6.2pt;letter-spacing:.14em;color:#9aa4b5;padding:0 3mm 1mm}
.row{background:#f4f6fa;border-radius:3mm;padding:1.6mm 3mm;margin-bottom:1.5mm}
.sec{display:flex;align-items:center;gap:2.5mm}
.sec .nm{font-weight:800;font-size:8.4pt;line-height:1.15;color:var(--space)}
.sec .tk{font-size:6.6pt;color:#5b6579;line-height:1.2}
.sec img{width:22mm;height:auto;margin-left:auto}
.badge{display:inline-block;font-weight:800;font-size:6.4pt;letter-spacing:.06em;color:#fff;border-radius:9mm;padding:.6mm 2.4mm;white-space:nowrap}
.sub{display:block;font-size:6.2pt;color:#9aa4b5;margin-top:.5mm}
.trend{font-size:7.2pt;line-height:1.3;color:#3a445f;padding-right:2mm}
.vig{font-weight:800;font-size:6.4pt;letter-spacing:.06em;white-space:nowrap}
.legend{font-size:6.4pt;color:#9aa4b5;line-height:1.45;margin-top:1.5mm}
.legend b{color:#5b6579}
.secpage .vbox{margin-top:0;height:56mm;padding:4.2mm 6mm 3mm;position:relative}
.secpage .vbox .levels{position:absolute;left:6mm;right:6mm;bottom:3mm}
.secpage .vhead{margin-bottom:2.6mm}
.secpage .chartblock{margin-top:2.6mm}
.sigbox{background:#f4f6fa;border-radius:4mm;padding:2.6mm 5mm;margin-top:2.4mm}
.sigbox .sh{display:flex;align-items:center;justify-content:space-between;margin-bottom:1mm}
.sigbox .k{font-weight:800;font-size:7.2pt;letter-spacing:.20em;color:var(--orange)}
.sigbox p{margin:0 0 .6mm;font-size:7.6pt;line-height:1.38;color:#3a445f}
.sigbox p b{color:var(--space)}
.srcline{font-size:7.2pt;color:var(--space);margin:0 0 2.5mm}
"""


def _badge(verdict, text=None):
    return (f'<span class="badge" style="background:{R.VERDICT_COLOR[verdict]}">'
            f'{R.VERDICT_GLYPH[verdict]} {text or verdict}</span>')


def build(cfg):
    """Build the multi-security PDF. Returns (pdf_path, checks dict)."""
    R.configure(cfg.get("outdir"), cfg.get("workdir"), cfg.get("fontdir"))
    R.ensure_fonts()
    import cairosvg
    from weasyprint import HTML

    motif_png = cairosvg.svg2png(bytestring=R.build_motif().encode(), output_width=4800)
    MOTIF = "data:image/png;base64," + base64.b64encode(motif_png).decode()

    secs = cfg["securities"]
    order = {"BULLISH": 0, "NEUTRAL": 1, "BEARISH": 2}
    secs = sorted(secs, key=lambda s: order[s["verdict"]])      # stable: keeps the given order
    npages = len(secs) + 2
    footer = f"Syz Research &middot; Technical Takes &middot; {cfg['date']}"
    years = cfg.get("years", 2)

    pages, rows, checks = [], [], {"pages": {}, "warnings": []}
    cover_targets = {}          # "__T_<TAG>__" in cover_text -> that security's implied target
    for k, s in enumerate(secs):
        page_no = k + 2
        R.DECIMALS = s.get("decimals", 1)
        R.YPAD = tuple(s.get("ypad", (0.90, 1.12)))
        tag = s["tag"]
        ov = s.get("overlays") or {}
        if ov.get("hline_from"):          # JSON keys are strings; the renderer matches numbers
            ov["hline_from"] = {float(k): v for k, v in ov["hline_from"].items()}
        p1 = str(R.WORKDIR / f"{tag}_c1.png")
        p2 = str(R.WORKDIR / f"{tag}_c2.png")
        sp = str(R.WORKDIR / f"{tag}_spark.png")
        R.build_chart1(s["xlsx"], p1, NO_RS=not s.get("relative_strength", True),
                       OVERLAYS=s.get("overlays"), HEIGHT_MM=CHART1_MM,
                       HIDE_TAGS=tuple(s.get("hide_tags", ())), YEARS=years,
                       RES_LEVEL=s.get("res_level"), SUP_LEVEL=s.get("sup_level"),
                       HIDE_LINES=tuple(s.get("hide_lines", ())))
        R.build_chart2(s["xlsx"], p2, YEARS=years, HEIGHT_MM=CHART2_MM)
        _sparkline(s["xlsx"], sp)

        analysis = list(s["analysis"])
        target_str = None
        tg = s.get("target")
        if isinstance(tg, dict):
            bt = R.bb_target(s["xlsx"], tg["breakout"], tg.get("direction", "up"))
            target_str = R.pf(round(bt["target"], R.DECIMALS))
            checks["pages"].setdefault(tag, {})["target_working"] = (
                f"first close {'above' if tg.get('direction','up')=='up' else 'below'} {R.pf(bt['level'])} "
                f"on {bt['bar']:%d %b %Y}; bandwidth {bt['bandwidth']*100:.2f}% -> {target_str}")
            analysis = [a.replace("__TARGET__", target_str) for a in analysis]
            cover_targets[f"__T_{tag}__"] = target_str

        sk, slabel, sig_html = R.page2_comment({"chart2_path": p2, "last": s["last"]})
        lv = (f'<div class="lv"><span class="k">LAST</span><span class="v">{s["last"]}</span></div>'
              f'<div class="lv"><span class="k">SUPPORT</span><span class="v">{s["supports"]}</span></div>'
              f'<div class="lv"><span class="k">RESISTANCE</span><span class="v">{s["resistances"]}</span></div>'
              + (f'<div class="lv"><span class="k">IMPLIED TARGET</span><span class="v">{target_str}</span></div>'
                 if target_str else "")
              + f'<div class="lv wide"><span class="k">INVALIDATION</span><span class="v">{s["invalidation"]}</span></div>')
        pages.append(f"""
<div class="page secpage">
  <div class="vbox" style="--vc:{R.VERDICT_COLOR[s['verdict']]}">
    <div class="vhead"><p class="vhl">{s['headline']}</p>
      <span class="pill">{R.VERDICT_GLYPH[s['verdict']]} {s['verdict']}</span></div>
    {''.join(f'<p>{a}</p>' for a in analysis)}
    <div class="levels">{lv}</div>
  </div>
  <div class="chartblock"><div class="chartwrap"><img src="{R.img_uri(p1)}" alt="chart"></div></div>
  <div class="sigbox"><div class="sh"><span class="k">BREAKOUT &amp; MOMENTUM SIGNALS</span>{_badge(sk, slabel)}</div>
    {sig_html}</div>
  <div class="chartblock"><div class="chartwrap"><img src="{R.img_uri(p2)}" alt="chart"></div></div>
  <div class="foot"><span>{footer}</span><span>page {page_no}/{npages}</span></div>
</div>""")

        sl = rs_slope_63(s["xlsx"]) if s.get("relative_strength", True) else None
        rs_cell = ("" if sl is None else
                   f'<span class="vig" style="color:{R.VERDICT_COLOR["BULLISH" if sl > 0 else "BEARISH"]}">'
                   f'{"&#9650; POSITIVE" if sl > 0 else "&#9660; NEGATIVE"}</span>'
                   f'<span class="sub">vs {s.get("bench_label", "")}</span>')
        rows.append(f"""
  <div class="row">
    <div class="sec"><div><div class="nm">{s['short']}</div><div class="tk">{s['ticker']} &middot; {s['last']}</div></div>
      <img src="{R.img_uri(sp)}" alt=""></div>
    <div>{_badge(s['verdict'])}<span class="sub">page {page_no}</span></div>
    <div class="trend">{s['trend']}</div>
    <div>{rs_cell}</div>
    <div>{_badge(sk, slabel)}<span class="sub">mechanical</span></div>
  </div>""")

    cover_text = cfg["cover_text"]
    for k_, v_ in cover_targets.items():
        cover_text = cover_text.replace(k_, v_)
    counts = {v: sum(1 for s in secs if s["verdict"] == v) for v in ("BULLISH", "NEUTRAL", "BEARISH")}
    chips = "".join(f'<span class="chip" style="background:{R.VERDICT_COLOR[v]}">{n} {v}</span>'
                    for v, n in counts.items())
    cover = f"""
<div class="page cover">
  <div class="hero">
    <img class="motif" src="{MOTIF}" alt="">
    <img class="logo" src="{R.LOGO}" alt="Syz">
    <div class="eyebrow">TECHNICAL ANALYSIS<br>{cfg['date']}</div>
    <div class="titleblock">
      <span class="tb">TECHNICAL TAKES</span>
      <div class="tagrow"><p class="tagline">Reading markets through trend, momentum and indicators</p></div>
      <p class="strip">{cfg['cover_strip']}</p>
    </div>
  </div>
  <div class="vbox" style="--vc:{R.VERDICT_COLOR['NEUTRAL']}">
    <div class="vhead"><p class="vhl">{cfg['cover_headline']}</p></div>
    <p>{cover_text}</p>
    <div class="chips">{chips}</div>
  </div>
  <p class="tbl-ttl">SECURITIES IN THIS ISSUE</p>
  <div class="thead"><span>SECURITY</span><span>VERDICT</span><span>TREND</span><span>RELATIVE STRENGTH</span><span>SIGNALS</span></div>
  {''.join(rows)}
  <p class="legend"><b>Verdict</b>: trend-first reading (200-day slope, trendline, structure of highs and lows); oscillators qualify risk only.
  <b>Relative strength</b>: direction of the price ratio to the benchmark over the last 63 trading days.
  <b>Signals</b>: mechanical breakout &amp; momentum reading (last 100-day band broken, 200-day slope); it can differ from the verdict by design.</p>
  <div class="foot"><span>{footer}</span><span>page 1/{npages}</span></div>
</div>"""

    disc = f"""
<div class="page">
  <div class="disc">
    <div class="dhead"><span class="k">{R.DISCLAIMER_TITLE}</span><p class="author">{cfg.get('author', 'Syz Research &middot; Syz Private Banking')}</p></div>
    <p class="srcline">{cfg['source_line']}</p>
    {R.DISCLAIMER_HTML}
  </div>
  <div class="foot"><span>{footer}</span><span>page {npages}/{npages}</span></div>
</div>"""

    css = (R.CSS.replace("file://None", f"file://{R.FONT_DIR}").replace("--vc:__VC__;", "").replace("__BODYPT__", str(cfg.get("body_pt", 8.4)))
           + MULTI_CSS)
    doc = R._endash(f"""<!DOCTYPE html><html lang="en"><head><meta charset="utf-8">
<title>Technical Takes &ndash; {_html.escape(cfg['slug'])}</title><style>{css}</style></head><body>
{cover}{''.join(pages)}{disc}
</body></html>""")

    rendered = HTML(string=doc, base_url=str(R.ROOT)).render()
    checks["n_pages"] = len(rendered.pages)
    if len(rendered.pages) != npages:
        checks["warnings"].append(f"pages: {len(rendered.pages)} (expected {npages})")
    for k, s in enumerate(secs):
        lines = R.paragraph_lines(doc, page=k + 1, cls="vbox")
        checks["pages"].setdefault(s["tag"], {})["paragraph_lines"] = lines
        if len(lines) != 2 or any(n > MAX_PARA_LINES for n in lines):
            checks["warnings"].append(f"{s['tag']}: paragraph lines {lines} (max 2 x {MAX_PARA_LINES})")
        bottom = R.block_bottom_mm(doc, k + 1, "chartblock")
        checks["pages"][s["tag"]]["bottom_mm"] = round(bottom, 1)
        if bottom > 279:
            checks["warnings"].append(f"{s['tag']}: page content overflows ({bottom:.1f} mm)")
    cb = R.block_bottom_mm(doc, 0, "legend")
    checks["cover_bottom_mm"] = round(cb, 1)
    if cb > 279:
        checks["warnings"].append(f"cover overflows ({cb:.1f} mm)")
    pdf = R.OUT / f"{cfg['slug']}.pdf"
    rendered.write_pdf(str(pdf))
    return pdf, checks
