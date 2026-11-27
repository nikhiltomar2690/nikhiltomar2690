#!/usr/bin/env python3
"""Generate the profile SVG cards (dark + pastel pink) from live GitHub data.

Counts public + private work via the GraphQL API using GH_TOKEN
(`repo` + `read:user`). Artwork in art/ is embedded into the hero and
contact cards. Output goes to assets/.
"""
import base64
import collections
import datetime as dt
import json
import os
import pathlib
import urllib.request
from html import escape

ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT = ROOT / "assets"
ART = ROOT / "art"
TOKEN = os.environ["GH_TOKEN"]

SANS = "Inter, -apple-system, BlinkMacSystemFont, 'Segoe UI', Helvetica, Arial, sans-serif"
MONO = "ui-monospace, 'SF Mono', SFMono-Regular, Menlo, Consolas, monospace"
BG = "#0d1117"
TYPE = "'Courier New', Courier, monospace"
CHIP = "#f9e0ea"
CHIP_TEXT = "#5a3446"
TEXT = "#ffffff"
MUTED = "#c9d1d9"
DIM = "#8b949e"
PINK = "#ffd3d9"
PINK2 = "#efadc9"
PINK3 = "#f9e0ea"
DEEP = "#3a2230"
RAMP = ["#efadc9", "#ffd3d9", "#f9e0ea", "#d9a3bb", "#b98aa0", "#8b6b7b"]


# ---------------------------------------------------------------- data

def gql(query):
    req = urllib.request.Request(
        "https://api.github.com/graphql",
        data=json.dumps({"query": query}).encode(),
        headers={"Authorization": f"bearer {TOKEN}", "User-Agent": "profile-svg"},
    )
    with urllib.request.urlopen(req) as r:
        body = json.load(r)
    if "errors" in body:
        raise SystemExit(body["errors"])
    return body["data"]["viewer"]


def fetch():
    now = dt.datetime.now(dt.timezone.utc)
    first = int(gql("query{viewer{createdAt}}")["createdAt"][:4])
    years = list(range(first, now.year + 1))
    parts = " ".join(
        f'y{y}: contributionsCollection(from:"{y}-01-01T00:00:00Z", to:"{y}-12-31T23:59:59Z")'
        "{contributionCalendar{totalContributions}}"
        for y in years
    )
    v = gql(
        "query{viewer{"
        "repositories(ownerAffiliations:[OWNER,COLLABORATOR,ORGANIZATION_MEMBER], first:100)"
        "{totalCount nodes{isFork languages(first:10, orderBy:{field:SIZE, direction:DESC})"
        "{edges{size node{name}}}}}"
        "pullRequests{totalCount} "
        "cal: contributionsCollection{contributionCalendar{totalContributions "
        "weeks{contributionDays{contributionCount}}}} " + parts + "}}"
    )
    per_year = {y: v[f"y{y}"]["contributionCalendar"]["totalContributions"] for y in years}
    langs = collections.Counter()
    for n in v["repositories"]["nodes"]:
        if not n["isFork"]:
            for e in n["languages"]["edges"]:
                langs[e["node"]["name"]] += e["size"]
    days = [d["contributionCount"] for w in v["cal"]["contributionCalendar"]["weeks"] for d in w["contributionDays"]]
    streak = 0
    for c in reversed(days[:-1] if days and days[-1] == 0 else days):
        if not c:
            break
        streak += 1
    total = sum(langs.values()) or 1
    return {
        "per_year": per_year,
        "lifetime": sum(per_year.values()),
        "last_year": v["cal"]["contributionCalendar"]["totalContributions"],
        "repos": v["repositories"]["totalCount"],
        "prs": v["pullRequests"]["totalCount"],
        "active": sum(1 for c in days if c),
        "streak": streak,
        "langs": [(k, s * 100 / total, RAMP[i]) for i, (k, s) in enumerate(langs.most_common(6))],
    }


def fmt(n):
    return f"{n:,}"


def embed(name):
    return "data:image/jpeg;base64," + base64.b64encode((ART / name).read_bytes()).decode()


# ---------------------------------------------------------------- primitives

def frame(w, h, body, rx=18, glow=True):
    glows = ""
    if glow:
        glows = f"""
  <ellipse cx="{w*0.85:.0f}" cy="-20" rx="{w*0.35:.0f}" ry="{h*0.8:.0f}" fill="url(#glow)">
    <animate attributeName="cx" values="{w*0.85:.0f};{w*0.75:.0f};{w*0.85:.0f}" dur="14s" repeatCount="indefinite"/>
  </ellipse>"""
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" fill="none">
<defs>
  <radialGradient id="glow"><stop offset="0" stop-color="{PINK2}" stop-opacity=".10"/><stop offset="1" stop-color="{PINK2}" stop-opacity="0"/></radialGradient>
  <linearGradient id="pink" x1="0" y1="0" x2="1" y2="0"><stop offset="0" stop-color="{PINK}"/><stop offset="1" stop-color="{PINK2}"/></linearGradient>
  <linearGradient id="edge" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="{PINK}" stop-opacity=".35"/><stop offset=".5" stop-color="#fff" stop-opacity=".05"/><stop offset="1" stop-color="{PINK2}" stop-opacity=".3"/></linearGradient>
  <pattern id="dots" width="22" height="22" patternUnits="userSpaceOnUse"><circle cx="1" cy="1" r="1" fill="{PINK}" fill-opacity=".05"/></pattern>
  <clipPath id="clip"><rect width="{w}" height="{h}" rx="{rx}"/></clipPath>
</defs>
<g clip-path="url(#clip)">
  <rect width="{w}" height="{h}" fill="{BG}"/>
  <rect width="{w}" height="{h}" fill="url(#dots)"/>{glows}
{body}
</g>
<rect x=".5" y=".5" width="{w-1}" height="{h-1}" rx="{rx-.5}" stroke="url(#edge)"/>
</svg>
"""


def sparkle(x, y, s=6, delay=0):
    return f"""<path d="M{x} {y-s} L{x+s*.25} {y-s*.25} L{x+s} {y} L{x+s*.25} {y+s*.25} L{x} {y+s} L{x-s*.25} {y+s*.25} L{x-s} {y} L{x-s*.25} {y-s*.25} Z" fill="{PINK}">
    <animate attributeName="opacity" values=".2;1;.2" dur="3s" begin="{delay}s" repeatCount="indefinite"/></path>"""


def badge(x, y, label, icon="", h=30, fs=12):
    """Reference-style badge: pink icon block + white label block, sharp corners."""
    iw = h if icon else 0
    tw = 24 + len(label) * fs * 0.78
    ic = f'<rect x="{x}" y="{y}" width="{iw}" height="{h}" fill="{CHIP}"/>{icon}' if icon else ""
    return f"""<g>{ic}
    <rect x="{x+iw}" y="{y}" width="{tw:.0f}" height="{h}" fill="#ffffff"/>
    <text x="{x+iw+tw/2:.0f}" y="{y+h/2+fs*0.36:.1f}" text-anchor="middle" font-family="{SANS}" font-size="{fs}" font-weight="700" fill="#24292f" letter-spacing="1.6">{escape(label.upper())}</text></g>""", iw + tw


def image_panel(name, x, y, w, h, fade_to="right"):
    fx = ("0", "1") if fade_to == "right" else ("1", "0")
    return f"""<defs>
    <linearGradient id="fade-{name[:3]}" x1="{fx[0]}" y1="0" x2="{fx[1]}" y2="0">
      <stop offset=".5" stop-color="{BG}" stop-opacity="0"/><stop offset="1" stop-color="{BG}" stop-opacity="1"/>
    </linearGradient>
  </defs>
  <image href="{embed(name)}" x="{x}" y="{y}" width="{w}" height="{h}" preserveAspectRatio="xMidYMid slice"/>
    <rect x="{x}" y="{y}" width="{w}" height="{h}" fill="url(#fade-{name[:3]})"/>"""


# ---------------------------------------------------------------- cards

def hero(d):
    w, h = 1200, 560
    iw = 382
    top_lang = d["langs"][0]
    metrics = [
        (fmt(d["lifetime"]), "lifetime contributions"),
        (fmt(d["last_year"]), "in the last year"),
        (fmt(d["prs"]), "pull requests"),
        (str(d["repos"]), "repositories"),
        (f"{top_lang[1]:.0f}%", top_lang[0]),
        (f"{d['streak']}d", "current streak"),
    ]
    mx = ""
    for i, (v, l) in enumerate(metrics):
        x = 450 + (i % 3) * 230
        y = 430 + (i // 3) * 66
        mx += f"""<text x="{x}" y="{y}" font-family="{SANS}" font-size="28" font-weight="600" fill="{TEXT}" letter-spacing="-.5">{v}</text>
  <text x="{x}" y="{y+22}" font-family="{TYPE}" font-size="13" fill="{PINK2}">{escape(l)}</text>"""
    body = f"""
  {image_panel("top.jpg", 0, 0, iw, h, "right")}
  {sparkle(1110, 70, 7, 0)}{sparkle(1150, 118, 4, 1.1)}{sparkle(1060, 140, 3, 2)}

  {badge(450, 60, "Building DevsUnite", icon=f'<circle cx="465" cy="75" r="4.5" fill="{PINK2}"><animate attributeName="opacity" values="1;.3;1" dur="2s" repeatCount="indefinite"/></circle>', h=30, fs=11)[0]}
  {badge(450 + 30 + 24 + 18 * 11 * 0.78 + 10, 60, "open to collab", h=30, fs=11)[0]}

  <text x="446" y="170" font-family="{SANS}" font-size="70" font-weight="800" fill="url(#pink)" letter-spacing="-3">Nikhil Tomar</text>
  <text x="450" y="210" font-family="{TYPE}" font-size="17" fill="{PINK2}" letter-spacing="1">full-stack engineer · AI products &lt;3</text>

  <text x="450" y="258" font-family="{SANS}" font-size="20" fill="{MUTED}">I design, build and ship AI products end to end —</text>
  <text x="450" y="286" font-family="{SANS}" font-size="20" fill="{MUTED}">from <tspan fill="{TEXT}" font-weight="600">LLM agents</tspan> to the apps people use every day.</text>

  <g font-family="{TYPE}" font-size="14" fill="{DIM}">
    <text x="450" y="334"><tspan fill="{PINK}">now   </tspan>AI hiring platform for tech teams</text>
    <text x="450" y="356"><tspan fill="{PINK}">stack </tspan>TypeScript · Next.js · Node · Python · Kotlin</text>
  </g>

  <line x1="450" y1="384" x2="1140" y2="384" stroke="{PINK}" stroke-opacity=".12"/>
  <line x1="450" y1="384" x2="560" y2="384" stroke="url(#pink)"/>
  {mx}"""
    return frame(w, h, body)


SECTIONS = [
    ("building", "01", "What I'm building", "products in the works"),
    ("numbers", "02", "By the numbers", "public + private contributions"),
    ("stack", "03", "Stack", "tools I reach for"),
    ("oss", "04", "Open source", "public work"),
]


def section(key, num, title, sub):
    w, h = 1200, 92
    body = f"""
  <rect x="28" y="26" width="3" height="40" rx="1.5" fill="url(#pink)"/>
  <text x="46" y="50" font-family="{SANS}" font-size="27" font-weight="700" fill="{TEXT}" letter-spacing="-.7">{escape(title)}</text>
  <text x="46" y="73" font-family="{TYPE}" font-size="14" fill="{PINK2}">{escape(sub)}</text>
  <line x1="520" y1="46" x2="1080" y2="46" stroke="{PINK}" stroke-opacity=".1"/>
  <line x1="520" y1="46" x2="600" y2="46" stroke="url(#pink)">
    <animate attributeName="x2" values="560;1080;560" dur="9s" repeatCount="indefinite"/></line>
  <text x="1164" y="58" text-anchor="end" font-family="{TYPE}" font-size="24" fill="{PINK}" fill-opacity=".6">{num}</text>"""
    return frame(w, h, body, rx=14, glow=False)


PROJECTS = [
    ("hiring", "DevsUnite Hiring", "AI recruiting agents", "in development",
     ["Describe a role in one line — agents source", "candidates, check them against the brief,", "and run outreach, screening and interviews."],
     ["TypeScript", "Postgres", "LLM agents"]),
    ("platform", "DevsUnite", "Developer community platform", "live",
     ["Jobs, mentorship and learning roadmaps", "for developers — plus the dashboards and", "APIs that run the whole ecosystem."],
     ["Next.js", "TypeScript", "Node.js"]),
    ("fitvoice", "FitVoice", "Voice-first AI fitness tracker", "beta",
     ["Talk to log workouts and meals; LLMs turn", "speech into structured data. Health Connect", "steps, all stored on-device."],
     ["Android", "TypeScript", "OpenRouter"]),
    ("jobsniper", "JobSniper", "Job-intelligence engine", "active",
     ["Scrapes, dedupes and ranks openings across", "job boards so the right roles surface first.", "Dockerised and schedule-driven."],
     ["Python", "Docker", "Scraping"]),
]


def project(p):
    key, title, sub, status, lines, tags = p
    w, h = 590, 250
    tag_svg, tx = "", 32
    for t in tags:
        tw = 16 + len(t) * 7.4
        b, bw_ = badge(tx, 196, t, h=26, fs=10.5)
        tag_svg += b
        tx += bw_ + 8
    desc = "".join(
        f'<text x="32" y="{124 + i*24}" font-family="{SANS}" font-size="15" fill="{MUTED}">{escape(l)}</text>'
        for i, l in enumerate(lines)
    )
    sw = 20 + len(status) * 8.4
    body = f"""
  <rect x="32" y="34" width="3" height="42" rx="1.5" fill="url(#pink)"/>
  <text x="48" y="54" font-family="{SANS}" font-size="24" font-weight="700" fill="{TEXT}" letter-spacing="-.6">{escape(title)}</text>
  <text x="48" y="77" font-family="{TYPE}" font-size="15" fill="{PINK2}">{escape(sub)}</text>
  <rect x="{558-sw:.0f}" y="36" width="{sw:.0f}" height="22" fill="{CHIP}"/>
  <text x="{558-sw/2:.0f}" y="51" text-anchor="middle" font-family="{SANS}" font-size="10.5" font-weight="700" fill="{CHIP_TEXT}" letter-spacing="1.2">{status.upper()}</text>
  {desc}
  {tag_svg}"""
    return frame(w, h, body)


def stats(d):
    w, h = 1200, 350
    ys = d["per_year"]
    top = max(ys.values()) or 1
    n = len(ys)
    bw, gap, base, hmax = 64, 26, 292, 118
    bars = ""
    for i, (y, c) in enumerate(ys.items()):
        bh = max(4, c / top * hmax)
        x = 64 + i * (bw + gap)
        last = i == n - 1
        delay = 0.15 * i
        bars += f"""
    <rect x="{x}" y="{base}" width="{bw}" height="0" rx="8" fill="{'url(#barg)' if last else '#21262d'}">
      <animate attributeName="height" from="0" to="{bh:.1f}" begin="{delay}s" dur=".9s" fill="freeze" calcMode="spline" keySplines=".2 .8 .2 1"/>
      <animate attributeName="y" from="{base}" to="{base-bh:.1f}" begin="{delay}s" dur=".9s" fill="freeze" calcMode="spline" keySplines=".2 .8 .2 1"/>
    </rect>
    <text x="{x+bw/2}" y="{base-bh-10:.1f}" text-anchor="middle" font-family="{SANS}" font-size="13" font-weight="600" fill="{TEXT if last else MUTED}" opacity="0">{fmt(c)}
      <animate attributeName="opacity" from="0" to="1" begin="{delay+.7}s" dur=".3s" fill="freeze"/></text>
    <text x="{x+bw/2}" y="{base+22}" text-anchor="middle" font-family="{MONO}" font-size="12" fill="{DIM}">{y}</text>"""
    lx, lw = 690, 446
    seg, cx = "", lx
    for name, pct, col in d["langs"]:
        sw = lw * pct / 100
        seg += f'<rect x="{cx:.1f}" y="112" width="{max(sw, 2):.1f}" height="12" fill="{col}"/>'
        cx += sw
    legend = ""
    for i, (name, pct, col) in enumerate(d["langs"]):
        lxp = lx + (i % 2) * 230
        lyp = 162 + (i // 2) * 36
        legend += f"""<circle cx="{lxp+6}" cy="{lyp-4}" r="5" fill="{col}"/>
    <text x="{lxp+20}" y="{lyp}" font-family="{SANS}" font-size="14" fill="{TEXT}">{escape(name)}</text>
    <text x="{lxp+200}" y="{lyp}" text-anchor="end" font-family="{MONO}" font-size="13" fill="{DIM}">{pct:.1f}%</text>"""
    body = f"""
  <defs><linearGradient id="barg" x1="0" y1="1" x2="0" y2="0"><stop offset="0" stop-color="{PINK2}"/><stop offset="1" stop-color="{PINK}"/></linearGradient>
  <clipPath id="lang"><rect x="{lx}" y="112" width="{lw}" height="12" rx="6"/></clipPath></defs>
  <text x="64" y="64" font-family="{TYPE}" font-size="16" fill="{PINK2}">contributions by year</text>
  <text x="64" y="94" font-family="{SANS}" font-size="15" fill="{MUTED}">Public + private · <tspan fill="{TEXT}" font-weight="600">{d['active']}</tspan> active days · <tspan fill="{TEXT}" font-weight="600">{d['streak']}</tspan>-day streak</text>
  {bars}
  <line x1="640" y1="48" x2="640" y2="310" stroke="{PINK}" stroke-opacity=".08"/>
  <text x="{lx}" y="64" font-family="{TYPE}" font-size="16" fill="{PINK2}">languages · all repos</text>
  <text x="{lx}" y="94" font-family="{SANS}" font-size="15" fill="{MUTED}">By code size across {d['repos']} repositories</text>
  <g clip-path="url(#lang)">{seg}</g>
  {legend}"""
    return frame(w, h, body, glow=False)


TOOLS = [
    ("languages", ["TypeScript", "JavaScript", "Python", "Kotlin", "Java", "C++"]),
    ("frontend", ["Next.js", "React", "Redux", "Tailwind", "MUI", "Vite"]),
    ("backend", ["Node.js", "Express", "PostgreSQL", "MongoDB", "Redis", "Prisma"]),
    ("ai + infra", ["LLM agents", "OpenRouter", "Docker", "AWS", "GCP", "Vercel"]),
]


def tools():
    w, h = 1200, 290
    rows = ""
    for r, (label, items) in enumerate(TOOLS):
        y = 48 + r * 56
        rows += f'<text x="48" y="{y+21}" font-family="{TYPE}" font-size="15" fill="{PINK2}">{label}</text>'
        x = 190
        for t in items:
            b, bw_ = badge(x, y, t, h=30, fs=11.5)
            rows += b
            x += bw_ + 10
    return frame(w, h, rows)


LINKS = [
    ("linkedin", "LinkedIn", "in/nikhil-tomar"),
    ("email", "Email", "nikhiltomar2690@gmail"),
    ("resume", "Résumé", "view experience"),
]


ICONS = {
    "linkedin": '<rect x="14" y="14" width="22" height="22" rx="4" fill="#0A66C2"/><path fill="#fff" d="M18.5 22h2.8v9h-2.8zM19.9 17.6a1.6 1.6 0 1 1 0 3.2 1.6 1.6 0 0 1 0-3.2zM23 22h2.7v1.3c.4-.8 1.4-1.5 2.9-1.5 3 0 3.5 2 3.5 4.5V31h-2.8v-4.3c0-1 0-2.4-1.4-2.4s-1.7 1.1-1.7 2.3V31H23z"/>',
    "email": '<rect x="13" y="16" width="24" height="18" rx="2" fill="#EA4335"/><path d="M14 18 L25 26 L36 18" stroke="#fff" stroke-width="2" fill="none"/>',
    "resume": '<path d="M17 13h11l6 6v18H17z" fill="#4285F4"/><path d="M28 13v6h6" fill="#a8c7fa"/><path d="M20 24h11M20 28h11M20 32h7" stroke="#fff" stroke-width="1.6"/>',
}


def button(key, label, hint):
    w, h = 250, 50
    body = f"""
  <rect width="50" height="50" fill="{CHIP}"/>
  {ICONS[key]}
  <rect x="50" width="{w-50}" height="50" fill="#ffffff"/>
  <text x="{50 + (w-50)/2:.0f}" y="31" text-anchor="middle" font-family="{SANS}" font-size="14" font-weight="700" fill="#24292f" letter-spacing="2">{escape(label.upper())}</text>"""
    return frame(w, h, body, rx=4, glow=False).replace('fill="url(#dots)"', 'fill="none"')


OSS = [
    ("leetcode", "leetcode-api-docker", "Self-hostable LeetCode data API", "TypeScript · Docker"),
    ("passwordless", "passwordless-auth", "Magic-link + JWT auth flow", "Node · Express · JWT"),
    ("mentorship", "devsunite_mentorship_api", "Mentorship booking API", "TypeScript · Node"),
    ("cryptoniks", "CryptoNiks", "Crypto market dashboard", "React · Chart.js"),
]


def oss(key, name, desc, stack):
    w, h = 590, 110
    body = f"""
  <text x="28" y="44" font-family="{MONO}" font-size="16" font-weight="600" fill="{TEXT}">{escape(name)}</text>
  <text x="28" y="72" font-family="{SANS}" font-size="14" fill="{MUTED}">{escape(desc)}</text>
  <text x="28" y="94" font-family="{TYPE}" font-size="13" fill="{PINK2}">{escape(stack)}</text>
  <text x="560" y="46" text-anchor="end" font-family="{SANS}" font-size="18" fill="{PINK}">↗</text>"""
    return frame(w, h, body, glow=False)


def contact():
    w, h = 1200, 460
    iw = 353
    body = f"""
  {image_panel("bottom.jpg", w - iw, 0, iw, h, "left")}
  {sparkle(110, 70, 6, .4)}{sparkle(150, 110, 3.5, 1.6)}
  <text x="64" y="120" font-family="{TYPE}" font-size="18" fill="{PINK2}">feel free to reach out &lt;3</text>
  <text x="60" y="190" font-family="{SANS}" font-size="52" font-weight="800" fill="{TEXT}" letter-spacing="-2">Let&apos;s build something</text>
  <text x="60" y="248" font-family="{SANS}" font-size="52" font-weight="800" fill="url(#pink)" letter-spacing="-2">worth shipping.</text>
  <text x="64" y="300" font-family="{SANS}" font-size="18" fill="{MUTED}">Open to collaborations, freelance builds and interesting problems.</text>
  <g font-family="{TYPE}" font-size="15" fill="{DIM}">
    <text x="64" y="352"><tspan fill="{PINK}">mail  </tspan>nikhiltomar2690@gmail.com</text>
    <text x="64" y="376"><tspan fill="{PINK}">web   </tspan>linkedin.com/in/nikhil-tomar-686a3921b</text>
  </g>
  <text x="64" y="424" font-family="{MONO}" font-size="11" fill="{DIM}" fill-opacity=".8">updated {dt.date.today():%b %d, %Y} · drawn from live GitHub data</text>"""
    return frame(w, h, body)


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    for old in OUT.glob("*"):
        old.unlink()
    d = fetch()
    (OUT / "hero.svg").write_text(hero(d))
    (OUT / "stats.svg").write_text(stats(d))
    (OUT / "tools.svg").write_text(tools())
    (OUT / "contact.svg").write_text(contact())
    for s in SECTIONS:
        (OUT / f"section-{s[0]}.svg").write_text(section(*s))
    for p in PROJECTS:
        (OUT / f"project-{p[0]}.svg").write_text(project(p))
    for k, l, hint in LINKS:
        (OUT / f"btn-{k}.svg").write_text(button(k, l, hint))
    for k, n, de, st in OSS:
        (OUT / f"oss-{k}.svg").write_text(oss(k, n, de, st))
    print(json.dumps({k: v for k, v in d.items() if k != "langs"}))


if __name__ == "__main__":
    main()
