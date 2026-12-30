"""Generate a self-contained executive dashboard from the TTC SQLite DB.

Each scope is independently aggregated with SQL and checked for reconciliation.
Navigation uses standard HTML links and CSS :target (one scope at a time).
Optional JavaScript improves menu behaviour without affecting calculations or filters.
The generated HTML contains only aggregate data, not individual incident records.

Run: python src/make_dashboard.py
"""
from calendar import month_abbr
from html import escape
from math import ceil, floor, log10
from pathlib import Path
import sqlite3

ROOT = Path(__file__).resolve().parents[1]
DB = ROOT / "data" / "processed" / "ttc.db"
DEST = ROOT / "dashboard" / "ttc-subway-delays-2024.html"
PAGES_DEST = ROOT / "docs" / "index.html"
DAYS = ("MONDAY", "TUESDAY", "WEDNESDAY", "THURSDAY", "FRIDAY", "SATURDAY", "SUNDAY")
LINES = {
    "YU": ("Line 1 · Yonge–University", "#f1c044"),
    "BD": ("Line 2 · Bloor–Danforth", "#45bc8a"),
    "SHP": ("Line 4 · Sheppard", "#ae8ade"),
    "OTHER": ("Other / unclassified", "#8f9eae"),
}
SOURCE = "https://open.toronto.ca/dataset/ttc-subway-delay-data/"
REPOSITORY = "https://github.com/Chij10ke/ttc-subway-delay-intelligence-2024"

CSS = """
:root{color-scheme:dark;--bg:#0d171d;--panel:#15242c;--panel2:#192d37;--edge:#30434d;--ink:#f3f7fa;--muted:#a9bbc7;--gold:#f1c044;--aqua:#4fc6b1;--red:#e36064;--blue:#6cb6de}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--ink);font:14px/1.52 -apple-system,BlinkMacSystemFont,"Segoe UI",sans-serif}
a{color:inherit}button,input,summary{font:inherit}
header{background:#0f1e26;border-bottom:1px solid var(--edge);border-top:4px solid #d83c45}
.head,.shell{max-width:1440px;margin:auto;padding:0 32px}.head{display:flex;justify-content:space-between;align-items:center;gap:24px;padding-top:22px;padding-bottom:22px}
.brand{display:flex;gap:14px;align-items:center}.brandmark{display:grid;grid-template-columns:repeat(3,7px);gap:4px;align-items:center;height:35px;padding:8px;background:#253942;border-radius:7px}.brandmark i{display:block;height:22px;border-radius:3px}.brandmark i:nth-child(1){background:var(--gold)}.brandmark i:nth-child(2){background:#45bc8a}.brandmark i:nth-child(3){background:#ae8ade}
h1{font-size:clamp(1.65rem,3.4vw,2.45rem);letter-spacing:-.055em;line-height:1.1;margin:0 0 5px}h2{margin:0;font-size:1.08rem;letter-spacing:-.025em}h3{margin:0;font-size:.97rem}
.subtitle,.muted,.micro{color:var(--muted)}.subtitle{margin:0;font-size:.84rem}.micro{font-size:.77rem}
.header-right{text-align:right;white-space:nowrap;font-size:.8rem}.header-right b{display:block;color:#e2ebef;font-size:.98rem}.header-right a{color:var(--aqua)}
.shell{padding-top:20px;padding-bottom:36px}
.filters{position:sticky;top:10px;z-index:20;display:flex;flex-wrap:wrap;align-items:flex-start;gap:8px;margin:0 0 17px;padding:12px;background:#14232b;border:1px solid var(--edge);border-radius:10px}
.filter-title{align-self:center;font-size:.78rem;font-weight:650;letter-spacing:.025em;color:var(--muted);margin-right:8px}
.filter-link,summary{font-size:.84rem;font-weight:600;border:1px solid #3b505a;border-radius:6px;padding:7px 13px;background:#1c303a;text-decoration:none;cursor:pointer;display:inline-block;white-space:nowrap}
.filter-link[aria-current="location"]{border-color:var(--aqua);color:var(--aqua);background:#1c3a40}
.filter-link:focus-visible,summary:focus-visible,.footer a:focus-visible{outline:2px solid var(--aqua);outline-offset:3px}
.filter-link:hover,summary:hover,details[open]>summary,summary.active-filter{border-color:var(--aqua);color:var(--aqua)}
.filter-group{position:relative}.filter-group summary::marker{content:""}.filter-group summary::-webkit-details-marker{display:none}.filter-group summary:after{content:"  ▾";color:var(--muted)}
.dropdown{width:max-content;min-width:185px;max-width:min(360px,85vw);max-height:320px;overflow:auto;position:absolute;z-index:8;top:calc(100% + 5px);left:0;padding:8px;background:#1e323e;border:1px solid var(--edge);border-radius:8px;box-shadow:0 15px 25px #0005}
.dropdown a{display:block;text-decoration:none;color:#e4edf1;font-size:.84rem;padding:6px 9px;border-radius:4px;overflow-wrap:anywhere}.dropdown a[aria-current="location"]{background:#29454d;color:var(--aqua);font-weight:650}.dropdown a:hover,.dropdown a:focus-visible{background:#38515d;color:white}
.filter-note{align-self:center;color:var(--muted);font-size:.76rem;margin-left:auto}
.scope{display:none;scroll-margin-top:86px}.scope:target,#scope-overview{display:block}.scope:target~#scope-overview{display:none}
.scope-head{display:flex;align-items:end;justify-content:space-between;gap:12px;margin:5px 0 15px}.scope-head h2{font-size:1.32rem}.scope-head .micro{margin:3px 0 0}
.scope-chip{background:#213b3e;border:1px solid #3b6465;padding:5px 10px;border-radius:5px;color:#a2e0d3;white-space:nowrap;font-size:.77rem}
.kpis{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:13px;margin-bottom:15px}
.kpi,.panel{background:var(--panel);border:1px solid var(--edge);border-radius:11px;padding:17px;min-width:0}
.kpi{position:relative;overflow:hidden;min-height:112px}.kpi:before{content:"";position:absolute;top:0;left:0;right:0;height:3px;background:var(--metric-color)}
.kpi .label{font-size:.78rem;color:var(--muted);font-weight:600}.kpi strong{display:block;font-size:clamp(1.65rem,3.15vw,2.55rem);letter-spacing:-.045em;line-height:1.12;margin:7px 0 4px;font-variant-numeric:tabular-nums}.kpi small{color:var(--muted);font-size:.74rem}
.overview-grid{display:grid;grid-template-columns:repeat(12,minmax(0,1fr));gap:14px}
.span-8{grid-column:span 8}.span-4{grid-column:span 4}.span-6{grid-column:span 6}.span-12{grid-column:1/-1}
.panel-head{display:flex;justify-content:space-between;align-items:flex-start;gap:8px;margin-bottom:13px}.panel-head p{margin:3px 0 0;font-size:.76rem;color:var(--muted)}.panel-tag{font-size:.72rem;color:var(--muted);white-space:nowrap}
.chart-scroll{overflow-x:auto}.trend-svg{display:block;width:100%;height:auto;min-width:380px;overflow:visible}
.axis{fill:#a9bbc7;font-size:10px}.gridline{stroke:#344953;stroke-width:1;stroke-dasharray:3 3}
.chart-note{display:flex;justify-content:space-between;gap:8px;border-top:1px solid var(--edge);padding-top:11px;margin-top:8px;color:var(--muted);font-size:.78rem}.chart-note strong{color:var(--ink);font-weight:650}
.stackbar{display:flex;gap:2px;height:17px;border-radius:5px;overflow:hidden;background:#2c414a;margin:16px 0}.stackbar span{min-width:0;display:block;height:100%}
.line-list{display:grid;gap:11px}.line-item{display:grid;grid-template-columns:9px 1fr auto auto;align-items:center;gap:8px;font-size:.8rem}.line-item i{height:9px;width:9px;border-radius:2px}.line-item strong{font-weight:650;font-variant-numeric:tabular-nums}.line-item small{color:var(--muted);font-size:.76rem;min-width:42px;text-align:right}
.zero{display:grid;grid-template-columns:89px 1fr;align-items:center;gap:14px;margin-top:17px;padding-top:14px;border-top:1px solid var(--edge)}
.ring{width:87px;height:87px;border-radius:50%;display:grid;place-items:center}.ring-inner{background:var(--panel);width:61px;height:61px;border-radius:50%;display:grid;place-items:center;font-size:1.03rem;font-weight:750;font-variant-numeric:tabular-nums}.zero-legend{display:grid;gap:6px}.legend-item{display:flex;align-items:center;gap:7px;font-size:.78rem;color:var(--muted)}.legend-item i{height:8px;width:8px;border-radius:2px}.legend-item b{color:var(--ink);font-weight:650;margin-left:auto}
.bars{display:grid;gap:9px}.bar-row{display:grid;grid-template-columns:minmax(105px,1.1fr) minmax(50px,1fr) auto;gap:9px;align-items:center;font-size:.78rem}.bar-row .bar-label{min-width:0;overflow-wrap:anywhere}.bar-row small{display:block;color:var(--muted);font-size:.72rem;line-height:1.25}.bar-track{height:9px;background:#293e48;border-radius:3px;overflow:hidden}.bar-fill{height:100%;border-radius:3px}.bar-row b{font-variant-numeric:tabular-nums;min-width:39px;text-align:right}
.heat-scroll{overflow-x:auto}.heatmap{display:grid;grid-template-columns:43px repeat(24,minmax(28px,1fr));gap:3px;min-width:735px;align-items:center}.heat-label{font-size:.7rem;color:var(--muted);text-align:center}.heat-day{color:var(--muted);font-size:.74rem;text-align:left;font-weight:600}.heat-cell{text-decoration:none;font-size:.69rem;text-align:center;border-radius:3px;line-height:24px;white-space:nowrap;font-variant-numeric:tabular-nums}.heat-cell:focus-visible,.heat-cell:hover{outline:2px solid white;outline-offset:1px}.heat-legend{display:flex;gap:6px;align-items:center;font-size:.72rem;color:var(--muted);margin-top:12px}.heat-legend i{width:18px;height:9px;display:block;border-radius:2px}
.hourly{display:grid;grid-template-columns:repeat(24,minmax(15px,1fr));gap:4px;min-width:410px;height:155px;align-items:end}.hour-slot{min-width:0;text-align:center;font-size:.68rem;color:var(--muted);font-variant-numeric:tabular-nums}.hour-track{height:130px;display:flex;align-items:end;border-bottom:1px solid var(--edge);margin-bottom:4px}.hour-fill{width:100%;border-radius:3px 3px 0 0;background:var(--blue);height:0}.hour-fill.peak{background:var(--gold)}.hour-slot:hover,.hour-slot:focus-visible{outline:1px solid #e9eef1;outline-offset:2px}
.insights{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:12px}.insight{background:#1b3039;border:1px solid #354b55;border-radius:8px;padding:13px}.insight .metric{font-size:1.35rem;font-weight:750;font-variant-numeric:tabular-nums;letter-spacing:-.03em}.insight h3{margin-top:4px}.insight p{color:var(--muted);margin:4px 0 0;font-size:.78rem}
.table-wrap{overflow:auto}table{width:100%;border-collapse:collapse;font-size:.82rem}th,td{text-align:left;padding:9px 9px;border-bottom:1px solid var(--edge)}td.num,th.num{text-align:right;font-variant-numeric:tabular-nums;white-space:nowrap}th{font-size:.69rem;color:var(--muted);text-transform:uppercase;letter-spacing:.05em}td small{display:block;color:var(--muted);font-size:.73rem}
.rank-table{margin-top:12px}.rank-table summary{background:#1d303a;width:100%;font-weight:600;padding:9px 12px}.rank-table summary:hover{color:var(--aqua)}.rank-table .table-wrap{padding-top:6px}
.footer{margin-top:22px;border-top:1px solid var(--edge);padding-top:13px;color:var(--muted);font-size:.76rem}.footer a{color:var(--aqua)}.footer p{margin:0}.footer-meta{display:flex;justify-content:space-between;align-items:center;gap:12px;flex-wrap:wrap;margin-top:13px;padding-top:13px;border-top:1px solid var(--edge)}.footer-meta strong{color:var(--ink)}.footer-links{display:flex;gap:16px;flex-wrap:wrap;align-items:center}.scroll-hint{display:none}
@media(max-width:950px){.span-8,.span-4{grid-column:span 12}.span-6{grid-column:span 6}.head,.shell{padding-left:20px;padding-right:20px}.filter-note{margin-left:0;width:100%}.scope{scroll-margin-top:146px}.zero{max-width:410px}.insights{grid-template-columns:1fr 1fr}}
@media(max-width:600px){
.head{align-items:flex-start;flex-direction:column;gap:10px}.header-right{text-align:left;white-space:normal}.kpis{grid-template-columns:repeat(2,minmax(0,1fr))}.span-6{grid-column:span 12}.shell,.head{padding-left:12px;padding-right:12px}.scope-head{align-items:flex-start;flex-direction:column}.panel,.kpi{padding:13px}.insights{grid-template-columns:1fr}.brandmark{display:none}
.filters{position:static;display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:8px;padding:10px}
.filter-title,.filter-link,.filter-note{grid-column:1/-1}.filter-title{margin:0}.filter-note{width:auto}.filter-link{text-align:center}
.filter-group{min-width:0}.filter-group[open]{grid-column:1/-1}.filter-group summary{display:block;text-align:center;white-space:normal}
.filter-group .dropdown{position:static;width:100%;min-width:0;max-width:none;max-height:280px;margin-top:6px;box-shadow:none}
.filter-link,summary{padding:10px 9px}.dropdown a{padding:10px 9px}.scope{scroll-margin-top:12px}
.chart-scroll,.heat-scroll,.table-wrap{max-width:100%;overscroll-behavior-x:contain}
.trend-svg{min-width:540px}.hourly{min-width:410px}.table-wrap table{min-width:580px}.heat-legend{flex-wrap:wrap}
.heat-legend span{flex-basis:100%;margin-left:0!important}.scroll-hint{display:block;color:var(--muted);font-size:.72rem;margin:7px 0 0}
.line-item{grid-template-columns:9px minmax(0,1fr) auto auto;gap:6px}.line-item span{overflow-wrap:anywhere}.footer-meta{align-items:flex-start;flex-direction:column}
}
@media(max-width:360px){.zero{grid-template-columns:1fr}.ring{margin:0 auto}.bar-row{grid-template-columns:minmax(80px,1fr) minmax(36px,.8fr) auto;gap:6px}.kpi strong{font-size:1.5rem}}
@media print{body{background:white;color:#111}.filters{display:none}.panel,.kpi,.insight{break-inside:avoid}.shell{padding:0}.scope{display:none}.scope:target,#scope-overview{display:block}.scope:target~#scope-overview{display:none}}
"""


NAVIGATION_JS = """
(() => {
  const nav = document.getElementById("filters");
  if (!nav) return;
  const menus = [...nav.querySelectorAll("details.filter-group")];
  const links = [...nav.querySelectorAll('a[href^="#scope-"]')];
  const closeMenus = (except = null) => {
    menus.forEach(menu => { if (menu !== except) menu.open = false; });
  };
  const updateCurrent = () => {
    const current = links.some(link => link.hash === location.hash)
      ? location.hash : "#scope-overview";
    links.forEach(link => {
      if (link.hash === current) link.setAttribute("aria-current", "location");
      else link.removeAttribute("aria-current");
    });
    menus.forEach(menu => {
      const summary = menu.querySelector("summary");
      const active = menu.querySelector('a[aria-current="location"]');
      if (active) summary.classList.add("active-filter");
      else summary.classList.remove("active-filter");
    });
  };
  menus.forEach(menu => {
    menu.addEventListener("toggle", () => { if (menu.open) closeMenus(menu); });
  });
  nav.addEventListener("click", event => {
    const link = event.target.closest('a[href^="#scope-"]');
    if (link) closeMenus();
  });
  document.addEventListener("click", event => {
    if (!nav.contains(event.target)) closeMenus();
  });
  document.addEventListener("keydown", event => {
    if (event.key === "Escape") {
      const openMenu = menus.find(menu => menu.open && menu.contains(document.activeElement));
      closeMenus();
      if (openMenu) openMenu.querySelector("summary").focus();
    }
  });
  window.addEventListener("hashchange", updateCurrent);
  updateCurrent();
})();
"""


def e(value):
    return escape(str(value), quote=True)


def f(value):
    return f"{int(value):,}"


def m(value):
    return f"{float(value):.2f}" if value is not None else "—"


def compact(value):
    return f"{value / 1000:.1f}k" if value >= 1000 else str(value)


def query(con, sql, params=()):
    return [dict(row) for row in con.execute(sql, params)]


def grouped(con, key, where, params, extra=""):
    return query(con, f"""SELECT {key}, COUNT(*) AS events,
       SUM(min_delay) AS delay_minutes, AVG(min_delay) AS average
       FROM events_normalized {where} GROUP BY {key} {extra}""", params)


def calculate(con, where="", params=()):
    k = query(con, f"""SELECT COUNT(*) AS events, COALESCE(SUM(min_delay),0) AS minutes,
           AVG(min_delay) AS average, AVG(CASE WHEN min_delay>0 THEN min_delay END) AS positive_avg,
           COALESCE(SUM(min_delay=0),0) AS zeros FROM events_normalized {where}""", params)[0]
    lines = grouped(con, "line_code", where, params, "ORDER BY delay_minutes DESC,line_code")
    stations = grouped(con, "station,line_code", where, params, "ORDER BY delay_minutes DESC,station,line_code LIMIT 10")
    hours = grouped(con, "hour", where, params, "ORDER BY hour")
    months = query(con, f"""SELECT substr(date,1,7) AS month, COUNT(*) AS events,
        SUM(min_delay) AS delay_minutes, AVG(min_delay) AS average
        FROM events_normalized {where} GROUP BY month ORDER BY month""", params)
    days = grouped(con, "day", where, params)
    heat = grouped(con, "day,hour", where, params)
    causes = query(con, f"""SELECT e.code, COALESCE(c.description,e.code) AS cause,
         COUNT(*) AS events, SUM(e.min_delay) AS delay_minutes, AVG(e.min_delay) AS average
         FROM events_normalized e LEFT JOIN delay_codes c ON e.code=c.code
         {where.replace('WHERE code ', 'WHERE e.code ')}
         GROUP BY e.code,c.description ORDER BY delay_minutes DESC,e.code""", params)
    for name, rows in [("line", lines), ("hour", hours), ("month", months),
                       ("weekday", days), ("heatmap", heat), ("cause", causes)]:
        if sum(r["delay_minutes"] for r in rows) != k["minutes"] or sum(r["events"] for r in rows) != k["events"]:
            raise AssertionError(f"{name} failed reconciliation for {where} {params}")
    return k, lines, stations, hours, months, days, heat, causes


def panel(title, detail, body, span=6, tag=""):
    return f'<section class="panel span-{span}"><div class="panel-head"><div><h2>{e(title)}</h2><p>{e(detail)}</p></div><span class="panel-tag">{e(tag)}</span></div>{body}</section>'


def kpi(label, value, note, color):
    return f'<div class="kpi" style="--metric-color:{color}"><div class="label">{e(label)}</div><strong>{e(value)}</strong><small>{e(note)}</small></div>'


def line_mix(k, lines):
    total = k["minutes"]
    by = {r["line_code"]: r for r in lines}
    stack, legend = [], []
    for code,(name,color) in LINES.items():
        minutes = by.get(code, {}).get("delay_minutes", 0)
        pct = minutes / total * 100 if total else 0
        stack.append(f'<span style="width:{pct:.4f}%;background:{color}" title="{e(name)}: {f(minutes)} minutes"></span>')
        legend.append(f'<div class="line-item"><i style="background:{color}"></i><span>{e(name)}</span><strong>{f(minutes)}</strong><small>{pct:.1f}%</small></div>')
    zero_pct = 100 * k["zeros"] / k["events"] if k["events"] else 0
    positive = k["events"] - k["zeros"]
    return f'''<div class="stackbar" aria-label="Delay minutes by line">{"".join(stack)}</div>
      <div class="line-list">{"".join(legend)}</div>
      <div class="zero"><div class="ring" style="background:conic-gradient(#4fc6b1 0% {zero_pct:.2f}%,#647583 {zero_pct:.2f}% 100%)"><div class="ring-inner">{zero_pct:.1f}%</div></div>
      <div><h3>Logged event mix</h3><div class="zero-legend"><div class="legend-item"><i style="background:#4fc6b1"></i>Zero-minute<b>{f(k["zeros"])}</b></div><div class="legend-item"><i style="background:#647583"></i>Positive delay<b>{f(positive)}</b></div></div></div></div>'''


def trend(months):
    by = {int(r["month"][-2:]): r["delay_minutes"] for r in months}
    values = [by.get(i,0) for i in range(1,13)]
    max_value = max(values) or 1
    # Round the upper plotting limit to a readable scale; all data points use it.
    rough = max(1, max_value / 4)
    magnitude = 10 ** floor(log10(rough))
    step = next(v * magnitude for v in (1, 2, 2.5, 5, 10) if v * magnitude >= rough)
    intervals = max(1, ceil(max_value / step))
    ceiling = step * intervals
    x0, y0, w, h = 56, 18, 680, 188
    pts = [(x0 + i*w/11, y0 + h*(1-v/ceiling)) for i,v in enumerate(values)]
    grid = []
    for n in range(intervals + 1):
        val = step * n
        y = y0 + h * (1 - n / intervals)
        grid.append(f'<line class="gridline" x1="{x0}" y1="{y:.2f}" x2="{x0+w}" y2="{y:.2f}"/><text class="axis" x="{x0-8}" y="{y+3:.2f}" text-anchor="end">{f(round(val))}</text>')
    line = " ".join(f"{x:.2f},{y:.2f}" for x,y in pts)
    area = f"M {x0},{y0+h} L " + " ".join(f"{x:.2f},{y:.2f}" for x,y in pts) + f" L {x0+w},{y0+h} Z"
    labels, circles = [], []
    for i,(x,y) in enumerate(pts):
        labels.append(f'<text class="axis" x="{x:.2f}" y="{y0+h+22}" text-anchor="middle">{month_abbr[i+1]}</text>')
        circles.append(f'<circle cx="{x:.2f}" cy="{y:.2f}" r="3.8" fill="#f1c044" stroke="#15242c" stroke-width="1.5"><title>{month_abbr[i+1]}: {f(values[i])} minutes</title></circle>')
    peak = values.index(max(values))+1
    return f'''<div class="chart-scroll"><svg class="trend-svg" viewBox="0 0 760 236" role="img" aria-label="Monthly delay minutes; peak {month_abbr[peak]} {f(max(values))} minutes">
       {"".join(grid)}<path d="{area}" fill="#f1c044" opacity=".10"/><polyline points="{line}" fill="none" stroke="#f1c044" stroke-width="2.8" stroke-linejoin="round" stroke-linecap="round"/>{"".join(circles)}{"".join(labels)}
       </svg></div><p class="scroll-hint">Scroll horizontally to view the full chart.</p><div class="chart-note"><span>Peak month <strong>{month_abbr[peak]} · {f(max(values))} min</strong></span><span>Monthly recorded totals</span></div>'''


def bar_list(rows, kind):
    high = max((r["delay_minutes"] for r in rows),default=0) or 1
    out = []
    for r in rows:
        if kind == "station":
            name = r["station"].title()
            label,color = LINES.get(r["line_code"],LINES["OTHER"])
            sub = f'<small>{e(label.split(" · ")[0])}</small>'
        else:
            name = r["day"].title()
            color = "#4fc6b1"
            sub = ""
        width = r["delay_minutes"]/high*100
        out.append(f'<div class="bar-row"><div class="bar-label">{e(name)}{sub}</div><div class="bar-track"><div class="bar-fill" style="width:{width:.3f}%;background:{color}"></div></div><b>{f(r["delay_minutes"])}</b></div>')
    return '<div class="bars">'+"".join(out)+"</div>"


def heatmap(heat):
    values = {(r["day"],r["hour"]):r["delay_minutes"] for r in heat}
    high = max(values.values(), default=0) or 1
    def color(v):
        t = v/high
        # Linear interpolation between a dark, quiet cell and warm golden peak.
        a,b=(34,52,63),(241,192,68)
        rgb=tuple(round(x+(y-x)*t) for x,y in zip(a,b))
        return f"rgb({rgb[0]},{rgb[1]},{rgb[2]})",("#12232b" if t>.53 else "#f3f7fa")
    out=['<div></div>']+[f'<span class="heat-label">{hour:02d}</span>' for hour in range(24)]
    for day in DAYS:
        out.append(f'<span class="heat-day">{day[:3].title()}</span>')
        for hour in range(24):
            v=values.get((day,hour),0)
            bg,fg=color(v)
            title=f'{day.title()} {hour:02d}:00 · {f(v)} delay minutes'
            out.append(f'<span class="heat-cell" tabindex="0" title="{e(title)}" aria-label="{e(title)}" style="background:{bg};color:{fg}">{compact(v)}</span>')
    legend=''.join(f'<i style="background:{color(high*t)[0]}"></i>' for t in (0,.25,.5,.75,1))
    peak=max(values,key=values.get) if values else (DAYS[0],0)
    return f'<div class="heat-scroll"><div class="heatmap" aria-label="Recorded delay minutes by weekday and hour">{"".join(out)}</div></div><p class="scroll-hint">Scroll horizontally to explore all hours.</p><div class="heat-legend">0 {legend} {f(high)} min <span style="margin-left:auto">Peak: {peak[0].title()} {peak[1]:02d}:00 · {f(values.get(peak,0))} min</span></div>'


def hourly(hours):
    by = {r["hour"]:r["delay_minutes"] for r in hours}
    high=max(by.values(),default=0) or 1
    out=[]
    for hour in range(24):
        v=by.get(hour,0)
        h=v/high*100
        title=f'{hour:02d}:00 · {f(v)} delay minutes'
        out.append(f'<div class="hour-slot" tabindex="0" title="{e(title)}" aria-label="{e(title)}"><div class="hour-track"><div class="hour-fill{" peak" if v==high else ""}" style="height:{h:.2f}%"></div></div>{hour:02d}</div>')
    peak = max(range(24), key=lambda h: by.get(h, 0))
    return (f'<div class="chart-scroll"><div class="hourly">{"".join(out)}</div></div>'
            f'<p class="scroll-hint">Scroll horizontally to view all hours.</p>'
            f'<div class="chart-note"><span>Peak hour <strong>{peak:02d}:00 · {f(by.get(peak, 0))} min</strong></span><span>Recorded delay minutes</span></div>')


def cause_table(rows,total):
    out=[]
    for r in rows[:10]:
        pct=100*r["delay_minutes"]/total if total else 0
        out.append(f'<tr><td>{e(r["cause"])}<small>{e(r["code"])}</small></td><td class="num">{f(r["events"])}</td><td class="num">{f(r["delay_minutes"])}</td><td class="num">{pct:.1f}%</td><td class="num">{m(r["average"])}</td></tr>')
    return '<p class="scroll-hint">Scroll horizontally to view all columns.</p><div class="table-wrap"><table><thead><tr><th>Reported cause</th><th class="num">Events</th><th class="num">Delay min</th><th class="num">Share</th><th class="num">Avg min/event</th></tr></thead><tbody>' + ''.join(out) + '</tbody></table></div>'


def insights(k,lines,hours,causes):
    if not k["events"]:
        return ""
    line=max(lines,key=lambda r:r["delay_minutes"])
    hour=max(hours,key=lambda r:r["delay_minutes"])
    cause=causes[0]
    name=LINES.get(line["line_code"],LINES["OTHER"])[0]
    share=100*line["delay_minutes"]/k["minutes"] if k["minutes"] else 0
    peak_share=100*hour["delay_minutes"]/k["minutes"] if k["minutes"] else 0
    return f'''<div class="insights">
      <div class="insight"><div class="metric" style="color:#f1c044">{share:.1f}%</div><h3>{e(name)}</h3><p>Largest share of delay minutes in this view. Investigate the specific station and incident drivers.</p></div>
      <div class="insight"><div class="metric" style="color:#6cb6de">{hour["hour"]:02d}:00</div><h3>Peak recorded hour</h3><p>{f(hour["delay_minutes"])} minutes ({peak_share:.1f}% of this view). Review response coverage at this hour.</p></div>
      <div class="insight"><div class="metric" style="color:#4fc6b1">{f(cause["delay_minutes"])} min</div><h3>{e(cause["cause"])}</h3><p>Largest total cause. Compare its frequency with average severity before choosing an intervention.</p></div>
      </div>'''


def render_scope(scope_id, label, report, overall):
    k,lines,stations,hours,months,days,heat,causes = report
    if not k["events"]:
        raise ValueError(f"No records for {label}")
    positive=k["events"]-k["zeros"]
    total=k["minutes"]
    share=100*total/overall["minutes"] if overall["minutes"] else 0
    cards="".join([
        kpi("Recorded incidents", f(k["events"]), f'{f(k["zeros"])} zero-minute logs', "#6cb6de"),
        kpi("Total delay minutes", f(total), f'{share:.1f}% of annual delay minutes', "#f1c044"),
        kpi("Average · all incidents", m(k["average"])+" min", "Includes zero-minute entries", "#ae8ade"),
        kpi("Average · positive delay", (m(k["positive_avg"])+" min") if k["positive_avg"] is not None else "—", f'{f(positive)} positive-delay entries', "#4fc6b1"),
    ])
    # Include true zeros for absent weekdays rather than mis-ordering the chart.
    by_day={r["day"]:r for r in days}
    ordered_days=[by_day.get(day,{"day":day,"delay_minutes":0}) for day in DAYS]
    freq=sorted(causes,key=lambda r:(-r["events"],r["code"]))
    severity=sorted(causes,key=lambda r:(-r["average"],r["code"]))
    top10sev=max(causes[:10],key=lambda r:r["average"])
    ranks=(cause_table(causes,total)
           +f'<details class="rank-table"><summary>Top 10 by number of logged events</summary>{cause_table(freq,total)}</details>'
           +f'<details class="rank-table"><summary>Top 10 by average severity</summary>{cause_table(severity,total)}</details>'
           +f'<p class="micro">Highest average in this view: {e(severity[0]["cause"])} ({m(severity[0]["average"])} min/event; {f(severity[0]["events"])} events). Highest average among the leading ten causes by total minutes: {e(top10sev["cause"])} ({m(top10sev["average"])} min/event; {f(top10sev["events"])} events). Small counts can produce unstable averages.</p>')
    blocks=[
        panel("Monthly delay trend","Aggregated delay minutes by calendar month",trend(months),8,"MINUTES"),
        panel("Line distribution","Share of selected delay minutes",line_mix(k,lines),4,"LINE MIX"),
        panel("Delay intensity by weekday and hour","Each cell is total delay minutes for that day/hour combination",heatmap(heat),12),
        panel("Top 10 station–line combinations","Ranked by total delay minutes",bar_list(stations,"station"),6),
        panel("Hourly delay pattern","Minutes accumulated across the selected scope",hourly(hours)+ '<div style="margin-top:18px;padding-top:13px;border-top:1px solid var(--edge)"><h3 style="margin-bottom:11px">By weekday</h3>'+bar_list(ordered_days,"day")+'</div>',6),
        panel("Delay causes","Top 10 by total delay minutes; alternate rankings below",ranks,12),
        panel("Operational insights","Use totals as a starting point for investigation, not estimates of passenger wait time.",insights(k,lines,hours,causes),12),
    ]
    return f'<article id="{scope_id}" class="scope"><div class="scope-head"><div><h2>{e(label)}</h2><p class="micro">2024 recorded incidents · All figures recalculated for this view</p></div><span class="scope-chip">{f(k["events"])} events</span></div><div class="kpis">{cards}</div><div class="overview-grid">{"".join(blocks)}</div></article>'


def menu(title,links):
    return f'<details class="filter-group" name="reporting-scope"><summary>{e(title)}</summary><div class="dropdown">'+''.join(f'<a href="#{e(sid)}">{e(label)}</a>' for sid,label in links)+'</div></details>'


def main():
    if not DB.exists():
        raise FileNotFoundError(f"Missing {DB}; run python run_project.py first.")
    with sqlite3.connect(DB) as con:
        con.row_factory=sqlite3.Row
        overall=calculate(con)
        # The known fixed-year benchmarks are intentionally strict.
        if (overall[0]["events"],overall[0]["minutes"]) != (26467,74274):
            raise ValueError("2024 baseline has changed; investigate before building.")
        scopes=[]
        line_links=[];month_links=[];day_links=[];cause_links=[]
        for code,(name,_) in LINES.items():
            sid=f"scope-line-{code.lower()}"
            scopes.append((sid,name,"WHERE line_code = ?",(code,)))
            line_links.append((sid,name))
        for month in range(1,13):
            sid=f"scope-month-{month:02d}"
            name=f"{month_abbr[month]} 2024"
            scopes.append((sid,name,"WHERE substr(date,1,7) = ?",(f"2024-{month:02d}",)))
            month_links.append((sid,name))
        for day in DAYS:
            sid=f"scope-day-{day.lower()}"
            scopes.append((sid,day.title(),"WHERE day = ?",(day,)))
            day_links.append((sid,day.title()))
        # Include leading causes by total and the top overall severity cause.
        # These are a clearly labeled subset, never a claim to filter every code.
        causes=overall[-1]
        selected=causes[:10]+[max(causes,key=lambda r:r["average"])]
        seen=set()
        for row in selected:
            code=row["code"]
            if code in seen: continue
            seen.add(code)
            sid=f"scope-cause-{len(seen)}"
            label=f'{row["cause"]} ({code})'
            scopes.append((sid,label,"WHERE code = ?",(code,)))
            cause_links.append((sid,label))
        views=[]
        for sid,label,where,params in scopes:
            report=calculate(con,where,params)
            views.append(render_scope(sid,label,report,overall[0]))
        views.append(render_scope("scope-overview","Annual overview",overall,overall[0]))
    nav=(f'<a class="filter-link" href="#scope-overview">All 2024</a>'
         +menu("Line",line_links)+menu("Month",month_links)+menu("Weekday",day_links)
         +menu("Leading causes",cause_links))
    page=f'''<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
    <title>TTC · Subway delay intelligence | 2024</title><style>{CSS}</style></head>
    <body><header><div class="head"><div class="brand"><div class="brandmark" aria-hidden="true"><i></i><i></i><i></i></div><div><h1>Subway delay intelligence</h1><p class="subtitle">Toronto Transit Commission · Service reliability analysis</p></div></div><div class="header-right"><b>2024 reporting year</b><a href="{SOURCE}">City of Toronto Open Data ↗</a></div></div></header>
    <main class="shell"><nav id="filters" class="filters" aria-label="Choose reporting scope"><span class="filter-title">EXPLORE</span>{nav}<span class="filter-note">Select one filter at a time</span></nav>
    <div class="views">{"".join(views)}</div>
    <footer class="footer"><p><strong>Methodology:</strong> SQL aggregates from the official 2024 TTC delay records. Other includes missing or ambiguous source line labels. Station names retain source abbreviations. Zero-minute logs contribute to event counts and overall averages. No ridership denominator is available; delay minutes are not passenger-level wait times. No cross-year cause comparisons. Independent analysis; not an official TTC publication.</p><div class="footer-meta"><span>Analysis by <strong>Emmanuel Chijioke</strong></span><div class="footer-links"><a href="{REPOSITORY}">View source on GitHub ↗</a><a href="{SOURCE}">Data source ↗</a><a href="#filters">Back to filters (resets scope)</a></div></div></footer>
    </main><script>{NAVIGATION_JS}</script></body></html>'''
    DEST.parent.mkdir(parents=True,exist_ok=True)
    DEST.write_text(page,encoding="utf-8")
    PAGES_DEST.parent.mkdir(parents=True,exist_ok=True)
    PAGES_DEST.write_text(page,encoding="utf-8")
    print(f"Built {len(views)} individually validated views: {DEST}")
    print(f"Annual totals: {f(overall[0]['events'])} events | {f(overall[0]['minutes'])} delay minutes")
    print("Line, month, weekday and leading-cause scopes work offline; JavaScript enhances menu navigation only.")


if __name__ == "__main__":
    main()
