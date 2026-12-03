"""Generate dark-themed stats and top-languages SVG cards from the GitHub GraphQL API."""
import json, os, sys, urllib.request
from html import escape

USER = os.environ.get("GH_USER", "itertius")
TOKEN = os.environ["GITHUB_TOKEN"]
OUT = os.environ.get("OUT_DIR", "assets")

BG, PANEL, LINE = "#02040a", "#0b1222", "#131d33"
TEXT, MUTED, ACCENT = "#eef2ff", "#b8c2da", "#fb923c"
FONT = "Verdana,Geneva,DejaVu Sans,sans-serif"

EXCLUDE = {"Jupyter Notebook"}  # notebook JSON dwarfs real code

QUERY = """
query($login:String!){ user(login:$login){
  followers{totalCount}
  pullRequests{totalCount}
  issues{totalCount}
  contributionsCollection{totalCommitContributions
    contributionCalendar{totalContributions weeks{contributionDays{date contributionCount}}}}
  repositories(ownerAffiliations:OWNER,isFork:false,first:100){
    totalCount
    nodes{ name pushedAt stargazerCount
      languages(first:10,orderBy:{field:SIZE,direction:DESC}){edges{size node{name color}}}}}
}}"""

def gql():
    req = urllib.request.Request(
        "https://api.github.com/graphql",
        data=json.dumps({"query": QUERY, "variables": {"login": USER}}).encode(),
        headers={"Authorization": f"bearer {TOKEN}", "User-Agent": "profile-cards"},
    )
    with urllib.request.urlopen(req, timeout=30) as r:
        d = json.load(r)
    if "errors" in d:
        sys.exit(json.dumps(d["errors"]))
    return d["data"]["user"]

def card(w, h, title, body, label):
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" role="img" aria-label="{escape(label)}">'
            f'<rect x=".5" y=".5" width="{w-1}" height="{h-1}" rx="12" fill="{BG}" stroke="{LINE}"/>'
            f'<circle cx="{w-28}" cy="28" r="4" fill="{ACCENT}"/><circle cx="{w-28}" cy="28" r="9" fill="none" stroke="{ACCENT}" stroke-opacity=".35"/>'
            f'<text x="24" y="36" font-family="{FONT}" font-size="16" font-weight="700" fill="{ACCENT}">{escape(title)}</text>'
            f'{body}</svg>')

def stats(u):
    repos = u["repositories"]["nodes"]
    rows = [
        ("Public repos", u["repositories"]["totalCount"]),
        ("Stars earned", sum(r["stargazerCount"] for r in repos)),
        ("Commits (this year)", u["contributionsCollection"]["totalCommitContributions"]),
        ("Pull requests", u["pullRequests"]["totalCount"]),
        ("Issues", u["issues"]["totalCount"]),
        ("Followers", u["followers"]["totalCount"]),
    ]
    body = ""
    for i, (k, v) in enumerate(rows):
        y = 70 + i * 26
        body += (f'<circle cx="30" cy="{y-4}" r="3" fill="{ACCENT}"/>'
                 f'<text x="44" y="{y}" font-family="{FONT}" font-size="13" fill="{MUTED}">{escape(k)}</text>'
                 f'<text x="360" y="{y}" font-family="{FONT}" font-size="13" font-weight="700" fill="{TEXT}" text-anchor="end">{v}</text>')
    return card(390, 70 + len(rows) * 26 + 6, "GitHub stats", body, "GitHub stats")

def langs(u):
    tot = {}
    for r in u["repositories"]["nodes"]:
        for e in r["languages"]["edges"]:
            n = e["node"]
            if n["name"] in EXCLUDE:
                continue
            t = tot.setdefault(n["name"], [0, n["color"] or MUTED])
            t[0] += e["size"]
    items = sorted(tot.items(), key=lambda x: -x[1][0])[:6]
    s = sum(v[0] for _, v in items) or 1
    bar, x, body = "", 24, ""
    for name, (size, color) in items:
        w = 342 * size / s
        bar += f'<rect x="{x:.1f}" y="52" width="{w:.1f}" height="8" fill="{color}"/>'
        x += w
    body += f'<clipPath id="c"><rect x="24" y="52" width="342" height="8" rx="4"/></clipPath><g clip-path="url(#c)">{bar}</g>'
    for i, (name, (size, color)) in enumerate(items):
        col, row = i % 2, i // 2
        px, py = 30 + col * 175, 100 + row * 36
        body += (f'<circle cx="{px}" cy="{py-4}" r="5" fill="{color}"/>'
                 f'<text x="{px+12}" y="{py}" font-family="{FONT}" font-size="12" fill="{TEXT}">{escape(name)}'
                 f'<tspan fill="{MUTED}"> {100*size/s:.1f}%</tspan></text>')
    return card(390, 70 + 6 * 26 + 6, "Top languages", body, "Top languages")

RAMP = [LINE, "#4a3118", "#885024", "#c46a28", ACCENT]
MONTHS = "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split()

def graph(u):
    cal = u["contributionsCollection"]["contributionCalendar"]
    weeks = cal["weeks"]
    peak = max((d["contributionCount"] for w in weeks for d in w["contributionDays"]), default=0) or 1
    cell, gap, x0, y0 = 11, 3, 24, 72
    w = x0 * 2 + len(weeks) * (cell + gap) - gap
    h = y0 + 7 * (cell + gap) + 30
    body, last_m, last_i = "", None, -9
    for i, wk in enumerate(weeks):
        x = x0 + i * (cell + gap)
        m = int(wk["contributionDays"][0]["date"][5:7]) - 1
        if m != last_m:
            if i - last_i >= 3:
                last_i = i
                body += f'<text x="{x}" y="{y0-10}" font-family="{FONT}" font-size="10" fill="{MUTED}">{MONTHS[m]}</text>'
            last_m = m
        for d in wk["contributionDays"]:
            c = d["contributionCount"]
            lvl = 0 if c == 0 else min(4, 1 + int(3 * (c - 1) / max(peak - 1, 1) + 0.5))
            dow = __import__("datetime").date.fromisoformat(d["date"]).isoweekday() % 7
            y = y0 + dow * (cell + gap)
            body += f'<rect x="{x}" y="{y}" width="{cell}" height="{cell}" rx="2" fill="{RAMP[lvl]}"><title>{d["date"]}: {c}</title></rect>'
    title = f'{cal["totalContributions"]} contributions in the last year'
    body += f'<text x="{x0}" y="{h-12}" font-family="{FONT}" font-size="11" fill="{MUTED}">{title}</text>'
    lx = w - x0 - 5 * (cell + gap)
    for i, c in enumerate(RAMP):
        body += f'<rect x="{lx + i*(cell+gap)}" y="{h-23}" width="{cell}" height="{cell}" rx="2" fill="{c}"/>'
    return card(w, h, "Contributions", body, title)

def fetch(url):
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "profile-cards"})
        with urllib.request.urlopen(req, timeout=20) as r:
            return json.load(r)
    except Exception as e:  # keep the card alive when a public API is down
        print("skip", url, e, file=sys.stderr)
        return None

def orbit(u):
    import datetime as dt
    now = dt.datetime.now(dt.timezone.utc)
    w, h = 790, 230
    body = ""
    # stylised world grid with the ISS marker
    mx, my, mw, mh = 24, 56, 360, 150
    body += f'<rect x="{mx}" y="{my}" width="{mw}" height="{mh}" rx="8" fill="{PANEL}" stroke="{LINE}"/>'
    for i in range(1, 12):
        body += f'<line x1="{mx+mw*i/12}" y1="{my}" x2="{mx+mw*i/12}" y2="{my+mh}" stroke="{LINE}"/>'
    for i in range(1, 6):
        body += f'<line x1="{mx}" y1="{my+mh*i/6}" x2="{mx+mw}" y2="{my+mh*i/6}" stroke="{LINE}"/>'
    iss = fetch("https://api.wheretheiss.at/v1/satellites/25544")
    if iss:
        x = mx + (iss["longitude"] + 180) / 360 * mw
        y = my + (90 - iss["latitude"]) / 180 * mh
        body += (f'<circle cx="{x:.1f}" cy="{y:.1f}" r="14" fill="none" stroke="{ACCENT}" stroke-opacity=".4"><animate attributeName="r" values="6;16;6" dur="3s" repeatCount="indefinite"/>'
                 f'<animate attributeName="stroke-opacity" values=".7;0;.7" dur="3s" repeatCount="indefinite"/></circle>'
                 f'<circle cx="{x:.1f}" cy="{y:.1f}" r="4" fill="{ACCENT}"/>')
        iss_txt = f'{iss["latitude"]:.1f}\u00b0, {iss["longitude"]:.1f}\u00b0 \u00b7 {iss["altitude"]:.0f} km \u00b7 {iss["velocity"]:,.0f} km/h'
    else:
        iss_txt = "unavailable"
    rows = [("ISS position", iss_txt)]
    nowz = now.strftime("%Y-%m-%dT%H:%M:%SZ")
    L = fetch(f"https://ll.thespacedevs.com/2.2.0/launch/upcoming/?limit=1&mode=list&ordering=net&net__gte={nowz}")
    if L and L.get("results"):
        r = L["results"][0]
        net = dt.datetime.fromisoformat(r["net"].replace("Z", "+00:00"))
        d = net - now
        eta = f'T-{d.days}d {d.seconds//3600}h' if d.days >= 0 else "now"
        rows.append(("Next launch", r["name"].split("|")[0].strip() + " \u00b7 " + eta))
    mine = [r for r in u["repositories"]["nodes"] if r["name"] != USER]
    if mine:
        last = max(dt.datetime.fromisoformat(r["pushedAt"].replace("Z", "+00:00")) for r in mine)
        days = (now - last).days
        rows.append(("Last ship", "today" if days == 0 else f"{days} day{'s' if days != 1 else ''} ago"))
    for i, (k, v) in enumerate(rows):
        y = 84 + i * 50
        body += (f'<text x="410" y="{y}" font-family="{FONT}" font-size="11" fill="{MUTED}" letter-spacing="1">{escape(k.upper())}</text>'
                 f'<text x="410" y="{y+20}" font-family="{FONT}" font-size="13" font-weight="700" fill="{TEXT}">{escape(v)}</text>')
    body += f'<text x="{w-24}" y="{h-10}" font-family="{FONT}" font-size="10" fill="{MUTED}" text-anchor="end">updated {now.strftime("%Y-%m-%d %H:%M")} UTC</text>'
    return card(w, h, "Space right now", body, "Space right now: ISS position, next launch, last ship")

if __name__ == "__main__":
    u = gql()
    os.makedirs(OUT, exist_ok=True)
    open(f"{OUT}/stats-card.svg", "w").write(stats(u))
    open(f"{OUT}/langs-card.svg", "w").write(langs(u))
    open(f"{OUT}/contrib-graph.svg", "w").write(graph(u))
    open(f"{OUT}/orbit-status.svg", "w").write(orbit(u))
    print("ok")
