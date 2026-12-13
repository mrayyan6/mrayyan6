"""Render three football-themed stat cards for the profile README.

  assets/season.svg   league table: goals, unbeaten run, club record, ...
  assets/form.svg     form guide: W / D / L pills for the last 10 weeks
  assets/scorers.svg  top scorers: repos ranked by commits in the last year

Everything comes from public GitHub data (the contribution calendar and the REST API),
so no third party widget service is involved. Each card is written independently: if one
source fails, that card keeps its previous file.

Usage: python scripts/stats.py [output_dir]
Set STATS_TOKEN (a token that can read your own repos) to include private repos by name.
Without it the script falls back to GITHUB_TOKEN or no token, and sees public repos only.
"""
import datetime as dt
import html
import json
import os
import re
import sys
import urllib.request

USER = "mrayyan6"
OUT = sys.argv[1] if len(sys.argv) > 1 else "assets"
TOKEN = os.environ.get("STATS_TOKEN") or os.environ.get("GITHUB_TOKEN")

W = 800
BG, PANEL, LINE = "#0d1117", "#161b22", "#30363d"
FG, MUTED = "#e6edf3", "#8b949e"
GREEN, AMBER, RED = "#26a641", "#d29922", "#da3633"
FONT = "Segoe UI, Helvetica, Arial, sans-serif"


def get(url, accept=None):
    headers = {"User-Agent": "profile-stats-svg"}
    if accept:
        headers["Accept"] = accept
    if TOKEN and "api.github.com" in url:
        headers["Authorization"] = f"Bearer {TOKEN}"
    req = urllib.request.Request(url, headers=headers)
    return urllib.request.urlopen(req, timeout=30).read().decode("utf-8")


def esc(s):
    return html.escape(str(s), quote=True)


def fmt_day(d):
    return f"{d.strftime('%b')} {d.day}"


def fmt_full(d):
    return f"{fmt_day(d)}, {d.year}"


def svg_open(height, label):
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{height}" '
        f'viewBox="0 0 {W} {height}" role="img" aria-label="{esc(label)}">'
        f'<rect width="{W}" height="{height}" rx="12" fill="{BG}"/>'
    )


def text(x, y, s, size=13, fill=FG, weight="normal", anchor="start", extra=""):
    return (
        f'<text x="{x}" y="{y}" font-family="{FONT}" font-size="{size}" fill="{fill}" '
        f'font-weight="{weight}" text-anchor="{anchor}" {extra}>{esc(s)}</text>'
    )


def write(name, parts):
    parts.append("</svg>")
    os.makedirs(OUT, exist_ok=True)
    path = os.path.join(OUT, name)
    with open(path, "w", encoding="utf-8") as f:
        f.write("\n".join(parts))
    print("wrote", path)


# ---------------------------------------------------------------- data

def fetch_calendar():
    page = get(f"https://github.com/users/{USER}/contributions")
    dates = dict(re.findall(r'data-date="([\d-]+)"[^>]*?id="(contribution-day-component-\d+-\d+)"', page))
    by_id = {v: k for k, v in dates.items()}
    days = {}
    for tid, n in re.findall(r'for="(contribution-day-component-\d+-\d+)"[^>]*>\s*(No|\d+)\s+contributions?\s+on', page):
        if tid in by_id:
            days[dt.date.fromisoformat(by_id[tid])] = 0 if n == "No" else int(n)
    if not days:
        raise RuntimeError("no contribution data found")
    return days


def streaks(days):
    """Return (current_len, current_range, longest_len, longest_range)."""
    ordered = sorted(days)
    best = (0, None)
    run, start = 0, None
    for d in ordered:
        if days[d] > 0:
            if run == 0:
                start = d
            run += 1
            if run > best[0]:
                best = (run, (start, d))
        else:
            run = 0
    # current streak: walk back from the latest day, forgiving a quiet "today"
    i = len(ordered) - 1
    if days[ordered[i]] == 0:
        i -= 1
    cur_end = ordered[i] if i >= 0 else None
    cur = 0
    while i >= 0 and days[ordered[i]] > 0:
        cur += 1
        i -= 1
    cur_range = (ordered[i + 1], cur_end) if cur else None
    return cur, cur_range, best[0], best[1]


# ---------------------------------------------------------------- cards

def card_season(days):
    total = sum(days.values())
    active = sum(1 for v in days.values() if v > 0)
    cur, cur_r, best, best_r = streaks(days)
    peak_day = max(days, key=lambda d: days[d])
    per_game = total / active if active else 0
    span = f"{fmt_full(min(days))} to {fmt_full(max(days))}"

    def rng(r):
        return f"{fmt_full(r[0])} to {fmt_full(r[1])}" if r else "kick off today"

    rows = [
        ("Goals", "contributions in the last 12 months", f"{total:,}"),
        ("Unbeaten run", f"current streak, {rng(cur_r)}", f"{cur} days"),
        ("Club record", f"longest streak, {rng(best_r)}", f"{best} days"),
        ("Matches played", "days with at least one contribution", f"{active}"),
        ("Goals per game", "average on an active day", f"{per_game:.1f}"),
        ("Best performance", f"most in one day, {fmt_full(peak_day)}", f"{days[peak_day]}"),
    ]
    top, row_h = 62, 40
    height = top + row_h * len(rows) + 14
    o = [svg_open(height, f"Season table for {USER}")]
    o.append(text(28, 34, "SEASON TABLE", 15, FG, "700", extra='letter-spacing="2"'))
    o.append(text(W - 28, 34, f"@{USER}  |  {span}", 12, MUTED, anchor="end"))
    o.append(f'<line x1="28" y1="{top - 10}" x2="{W - 28}" y2="{top - 10}" stroke="{LINE}"/>')
    for i, (name, sub, val) in enumerate(rows):
        y = top + i * row_h
        if i % 2 == 0:
            o.append(f'<rect x="16" y="{y}" width="{W - 32}" height="{row_h - 4}" rx="6" fill="{PANEL}"/>')
        zone = GREEN if i < 3 else LINE
        o.append(f'<rect x="16" y="{y}" width="4" height="{row_h - 4}" rx="2" fill="{zone}"/>')
        mid = y + (row_h - 4) / 2 + 5
        o.append(text(40, mid, str(i + 1), 13, MUTED))
        o.append(text(70, mid, name, 15, FG, "600"))
        o.append(text(230, mid, sub, 12, MUTED))
        o.append(text(W - 36, mid, val, 17, FG, "700", "end"))
    write("season.svg", o)


def week_start(d):
    """Sunday on or before d (GitHub weeks start on Sunday)."""
    return d - dt.timedelta(days=(d.weekday() + 1) % 7)


def card_form(days):
    today = max(days)
    this_week = week_start(today)
    weeks = [this_week - dt.timedelta(weeks=k) for k in range(10, 0, -1)]  # 10 finished weeks
    results = []
    for ws in weeks:
        active = sum(1 for k in range(7) if days.get(ws + dt.timedelta(days=k), 0) > 0)
        goals = sum(days.get(ws + dt.timedelta(days=k), 0) for k in range(7))
        res = "W" if active >= 4 else "D" if active >= 1 else "L"
        results.append((ws, res, active, goals))

    height = 168
    o = [svg_open(height, f"Form guide for {USER}")]
    o.append(text(28, 34, "FORM GUIDE", 15, FG, "700", extra='letter-spacing="2"'))
    o.append(text(W - 28, 34, "last 10 weeks, oldest to newest", 12, MUTED, anchor="end"))
    colors = {"W": GREEN, "D": AMBER, "L": RED}
    gap = (W - 56) / 10
    for i, (ws, res, active, goals) in enumerate(results):
        cx = 28 + gap * i + gap / 2
        ring = ' stroke="#ffffff" stroke-width="2"' if i == len(results) - 1 else ""
        o.append(f'<circle cx="{cx:.1f}" cy="80" r="22" fill="{colors[res]}"{ring}>'
                 f'<title>Week of {fmt_day(ws)}: {active} active days, {goals} contributions</title></circle>')
        o.append(text(f"{cx:.1f}", 86, res, 17, "#ffffff", "700", "middle"))
        o.append(text(f"{cx:.1f}", 124, fmt_day(ws), 11, MUTED, anchor="middle"))
    o.append(text(W / 2, height - 10, "W: 4+ active days   |   D: 1 to 3 active days   |   L: a quiet week",
                  11, MUTED, anchor="middle", extra='xml:space="preserve"'))
    write("form.svg", o)


def card_scorers():
    since = (dt.datetime.now(dt.timezone.utc) - dt.timedelta(days=365)).strftime("%Y-%m-%dT%H:%M:%SZ")
    repos, page = [], 1
    while True:
        # /user/repos includes private repos when the token allows it; /users/... is public only
        base = ("https://api.github.com/user/repos?affiliation=owner&visibility=all"
                if os.environ.get("STATS_TOKEN") else f"https://api.github.com/users/{USER}/repos?type=owner")
        batch = json.loads(get(f"{base}&per_page=100&sort=pushed&page={page}"))
        repos += [r for r in batch if r["owner"]["login"].lower() == USER.lower()]
        if len(batch) < 100:
            break
        page += 1
    tally, seen_heads = [], set()
    repos.sort(key=lambda r: r["private"])  # public copies first, so a private mirror is the one dropped
    for r in repos:
        if r.get("fork") or r["name"] == USER:
            continue
        if (r.get("pushed_at") or "") < since:
            continue
        count, page, head = 0, 1, None
        while True:
            batch = json.loads(get(
                f"https://api.github.com/repos/{USER}/{r['name']}/commits"
                f"?author={USER}&since={since}&per_page=100&page={page}"))
            count += len(batch)
            if head is None and batch:
                head = batch[0]["sha"]
            if len(batch) < 100:
                break
            page += 1
        if count and head not in seen_heads:  # identical latest commit means a mirror of another repo
            seen_heads.add(head)
            tally.append((r["name"], count))
    if not tally:
        raise RuntimeError("no recent commits found")
    tally.sort(key=lambda t: -t[1])
    tally = tally[:6]
    mx = tally[0][1]

    top, row_h = 62, 34
    height = top + row_h * len(tally) + 14
    o = [svg_open(height, f"Top scorers for {USER}")]
    o.append(text(28, 34, "TOP SCORERS", 15, FG, "700", extra='letter-spacing="2"'))
    o.append(text(W - 28, 34, "commits per repo, last year", 12, MUTED, anchor="end"))
    o.append(f'<line x1="28" y1="{top - 10}" x2="{W - 28}" y2="{top - 10}" stroke="{LINE}"/>')
    bar_x, bar_w = 250, W - 250 - 110
    for i, (name, n) in enumerate(tally):
        y = top + i * row_h
        mid = y + 18
        o.append(text(28, mid + 4, str(i + 1), 13, MUTED))
        o.append(text(52, mid + 4, name, 14, FG, "600"))
        w = max(8, bar_w * n / mx)
        o.append(f'<rect x="{bar_x}" y="{mid - 8}" width="{bar_w}" height="16" rx="8" fill="{PANEL}"/>')
        o.append(f'<rect x="{bar_x}" y="{mid - 8}" width="{w:.1f}" height="16" rx="8" fill="{GREEN}"/>')
        o.append(f'<circle cx="{bar_x + w - 8:.1f}" cy="{mid}" r="6" fill="#f5f5f5" stroke="#111"/>')
        o.append(text(W - 28, mid + 4, f"{n:,} goals", 13, FG, "600", "end"))
    write("scorers.svg", o)


def main():
    failed = []
    try:
        days = fetch_calendar()
        card_season(days)
        card_form(days)
    except Exception as e:
        failed.append(f"season/form: {e}")
    try:
        card_scorers()
    except Exception as e:
        failed.append(f"scorers: {e}")
    for f in failed:
        print("skipped", f, file=sys.stderr)
    if len(failed) == 2:
        sys.exit(1)


if __name__ == "__main__":
    main()
