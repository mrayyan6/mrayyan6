"""Render assets/football.svg: a football bouncing across the GitHub contribution graph.

Reads the public contribution graph of USER, draws it as an SVG and animates a ball that
bounces from the top of one column of activity to the next (SMIL, works inside a README).
Usage: python scripts/football.py [output_path]
"""
import re
import sys
import urllib.request

USER = "mrayyan6"
OUT = sys.argv[1] if len(sys.argv) > 1 else "assets/football.svg"

CELL, GAP = 11, 3
STEP = CELL + GAP
PAD = 22
TOP = 4  # margin above the highest point of the bounce
COLORS = ["#161b22", "#0e4429", "#006d32", "#26a641", "#39d353"]
R = 7  # ball radius
LAND_EVERY = 3  # the ball lands every N columns
DUR = 13  # seconds for one pass


def fetch():
    req = urllib.request.Request(
        f"https://github.com/users/{USER}/contributions",
        headers={"User-Agent": "profile-football-svg"},
    )
    return urllib.request.urlopen(req, timeout=30).read().decode("utf-8")


def parse(html):
    days = {}
    for m in re.finditer(r'data-date="([\d-]+)"[^>]*?data-level="(\d)"', html):
        days[m.group(1)] = int(m.group(2))
    total = re.search(r"([\d,]+)\s+contributions\s+in the last year", html)
    return days, (total.group(1) if total else None)


def build_columns(days):
    """Group days into week columns (Sunday first) like GitHub does."""
    import datetime as dt

    dates = sorted(days)
    first = dt.date.fromisoformat(dates[0])
    offset = (first.weekday() + 1) % 7  # Sunday = 0
    cols = []
    col = [None] * offset
    for d in dates:
        col.append(days[d])
        if len(col) == 7:
            cols.append(col)
            col = []
    if col:
        col += [None] * (7 - len(col))
        cols.append(col)
    return cols


def bounce_height(i):
    return 12 + 6 * ((i * 7) % 3)


def top_rows(cols):
    tops = []
    for col in cols:
        t = None
        for ri, lvl in enumerate(col):
            if lvl is not None and lvl > 0 and t is None:
                t = ri
        if t is None:
            valid = [i for i, v in enumerate(col) if v is not None]
            t = valid[-1] if valid else 6
        tops.append(t)
    return tops


def main():
    days, total = parse(fetch())
    if not days:
        sys.exit("no contribution data found, keeping the old file")
    cols = build_columns(days)
    n = len(cols)
    width = PAD * 2 + n * STEP - GAP
    # size the sky to the real bounce so there is no dead space above the ball
    rel = [t * STEP - R for t in top_rows(cols)]
    rp = [rel[i] for i in range(0, n, LAND_EVERY)]
    if (n - 1) % LAND_EVERY:
        rp.append(rel[n - 1])
    hi = min(rp)
    for i in range(len(rp) - 1):
        hi = min(hi, min(rp[i], rp[i + 1]) - bounce_height(i))
    grid_y = TOP + int(-hi + R)
    height = grid_y + 7 * STEP - GAP + PAD + 14

    out = []
    out.append(
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
        f'viewBox="0 0 {width} {height}" role="img" aria-label="A football bouncing across my GitHub contribution graph">'
    )
    out.append(f'<rect width="{width}" height="{height}" rx="12" fill="#0d1117"/>')

    # grid + surface heights
    land = []
    for ci, col in enumerate(cols):
        x = PAD + ci * STEP
        top_row = None
        for ri, lvl in enumerate(col):
            if lvl is None:
                continue
            if lvl > 0 and top_row is None:
                top_row = ri
            y = grid_y + ri * STEP
            out.append(f'<rect x="{x}" y="{y}" width="{CELL}" height="{CELL}" rx="2" fill="{COLORS[lvl]}"/>')
        if top_row is None:
            valid = [i for i, v in enumerate(col) if v is not None]
            top_row = valid[-1] if valid else 6
        land.append((x + CELL / 2, grid_y + top_row * STEP - R))

    # landing points
    pts = [land[i] for i in range(0, n, LAND_EVERY)]
    if (n - 1) % LAND_EVERY:
        pts.append(land[n - 1])
    xs, ys, kt, splines = [], [], [], []
    seg = len(pts) - 1
    total_keys = 2 * seg
    for i, (px, py) in enumerate(pts):
        xs.append(px)
        ys.append(py)
        if i < seg:
            nx, ny = pts[i + 1]
            peak = min(py, ny) - bounce_height(i)
            xs.append((px + nx) / 2)
            ys.append(peak)
    keys = len(xs)
    kt = [f"{k / (keys - 1):.4f}" for k in range(keys)]
    spl = []
    for k in range(keys - 1):
        spl.append("0.15 0.65 0.35 1" if k % 2 == 0 else "0.65 0 0.85 0.35")
    # x moves linearly in time
    xvals = ";".join(f"{x:.1f},0" for x in xs)
    yvals = ";".join(f"0,{y:.1f}" for y in ys)
    ktxt = ";".join(kt)
    lin = ";".join("0 0 1 1" for _ in range(keys - 1))
    spline = ";".join(spl)

    ball = (
        f'<circle r="{R}" fill="#f5f5f5" stroke="#111" stroke-width="1"/>'
        '<polygon points="0,-3.6 3.4,-1.1 2.1,2.9 -2.1,2.9 -3.4,-1.1" fill="#111"/>'
        '<path d="M0,-3.6 L0,-7 M3.4,-1.1 L6.6,-2.2 M2.1,2.9 L4,5.8 M-2.1,2.9 L-4,5.8 M-3.4,-1.1 L-6.6,-2.2" '
        'stroke="#111" stroke-width="1" fill="none"/>'
    )
    out.append(
        f'<g><animateTransform attributeName="transform" type="translate" values="{xvals}" keyTimes="{ktxt}" '
        f'calcMode="linear" dur="{DUR}s" repeatCount="indefinite"/>'
        f'<g><animateTransform attributeName="transform" type="translate" values="{yvals}" keyTimes="{ktxt}" '
        f'calcMode="spline" keySplines="{spline}" dur="{DUR}s" repeatCount="indefinite"/>'
        f'<g><animateTransform attributeName="transform" type="rotate" from="0" to="720" dur="{DUR}s" repeatCount="indefinite"/>'
        f"{ball}</g></g></g>"
    )

    label = f"@{USER}" + (f"  ·  {total} contributions in the last year" if total else "")
    out.append(
        f'<text x="{PAD}" y="{height - 10}" font-family="Segoe UI, Helvetica, Arial, sans-serif" '
        f'font-size="11" fill="#8b949e">{label}</text>'
    )
    out.append("</svg>")
    with open(OUT, "w", encoding="utf-8") as f:
        f.write("\n".join(out))
    print(f"wrote {OUT}: {n} columns, {len(pts)} landings")


if __name__ == "__main__":
    main()
