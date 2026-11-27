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
TYPE = MONO
CHIP = "#d4d4d4"
CHIP_TEXT = "#111111"
TEXT = "#ffffff"
MUTED = "#c4c4c4"
DIM = "#8a8a8a"
PINK = "#ffffff"
PINK2 = "#d4d4d4"
PINK3 = "#e5e5e5"
DEEP = "#262626"
RAMP = ["#ffffff", "#d4d4d4", "#a3a3a3", "#737373", "#525252", "#3a3a3a"]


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

  {badge(450, 60, "Building DevsUnite", icon=f'<circle cx="465" cy="75" r="4.5" fill="{PINK2}"><animate attributeName="opacity" values="1;.3;1" dur="2s" repeatCount="indefinite"/></circle>', h=30, fs=11)[0]}
  {badge(450 + 30 + 24 + 18 * 11 * 0.78 + 10, 60, "open to collab", h=30, fs=11)[0]}

  <text x="446" y="170" font-family="{SANS}" font-size="70" font-weight="800" fill="url(#pink)" letter-spacing="-3">Nikhil Tomar</text>
  <text x="450" y="210" font-family="{TYPE}" font-size="17" fill="{PINK2}" letter-spacing="1">Full-stack engineer · AI products</text>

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


# ---------------------------------------------------------------- editorial blocks

LINE = "#262626"


def plain(w, h, body):
    """Full-bleed block on the page colour: no border, no glow, no radius."""
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" fill="none">
<rect width="{w}" height="{h}" fill="{BG}"/>
{body}
</svg>
"""


SECTIONS = [
    ("work", "01", "Selected work", "2024 — now"),
    ("numbers", "02", "By the numbers", "public + private"),
    ("stack", "03", "Stack", "daily drivers"),
    ("oss", "04", "Open source", "on GitHub"),
]


def section(key, num, title, aside):
    w, h = 1200, 120
    body = f"""
  <text x="0" y="40" font-family="{MONO}" font-size="13" fill="{DIM}" letter-spacing="2">{num}</text>
  <text x="-2" y="92" font-family="{SANS}" font-size="44" font-weight="700" fill="{TEXT}" letter-spacing="-1.6">{escape(title)}</text>
  <text x="1200" y="92" text-anchor="end" font-family="{MONO}" font-size="13" fill="{DIM}" letter-spacing="1">{escape(aside)}</text>
  <line x1="0" y1="118.5" x2="1200" y2="118.5" stroke="{TEXT}" stroke-opacity=".9"/>"""
    return plain(w, h, body)


PROJECTS = [
    ("DevsUnite Hiring", "AI recruiting agents — a role brief in, a vetted shortlist out.",
     "TypeScript · Postgres · LLM agents", "In development"),
    ("DevsUnite", "Developer community: jobs, mentorship and learning roadmaps.",
     "Next.js · TypeScript · Node", "Live"),
    ("FitVoice", "Voice-first fitness tracker; speech becomes structured logs.",
     "Android · TypeScript · OpenRouter", "Beta"),
    ("JobSniper", "Job-intelligence engine that scrapes, dedupes and ranks roles.",
     "Python · Docker", "Active"),
]


def projects():
    rh = 118
    w, h = 1200, rh * len(PROJECTS) + 2
    rows = ""
    for i, (name, desc, stack, status) in enumerate(PROJECTS):
        y = i * rh
        live = status == "Live"
        dot = (f'<circle cx="{1200 - len(status) * 8.6 - 14:.0f}" cy="{y+41}" r="3.5" fill="{TEXT}"/>' if live else
               f'<circle cx="{1200 - len(status) * 8.6 - 14:.0f}" cy="{y+41}" r="3.5" stroke="{DIM}" stroke-width="1.2"/>')
        rows += f"""
  <text x="0" y="{y+46}" font-family="{MONO}" font-size="13" fill="{DIM}">{i+1:02d}</text>
  <text x="80" y="{y+50}" font-family="{SANS}" font-size="32" font-weight="700" fill="{TEXT}" letter-spacing="-1">{escape(name)}</text>
  <text x="80" y="{y+84}" font-family="{SANS}" font-size="17" fill="{MUTED}">{escape(desc)}</text>
  <text x="1200" y="{y+46}" text-anchor="end" font-family="{MONO}" font-size="13" fill="{TEXT}" letter-spacing="1">{escape(status.upper())}</text>
  {dot}
  <text x="1200" y="{y+84}" text-anchor="end" font-family="{MONO}" font-size="13" fill="{DIM}">{escape(stack)}</text>
  <line x1="0" y1="{y+rh-.5}" x2="1200" y2="{y+rh-.5}" stroke="{LINE}"/>"""
    return plain(w, h, rows)


def stats(d):
    w, h = 1200, 330
    ys = d["per_year"]
    top = max(ys.values()) or 1
    n = len(ys)
    bars, bw, gap, base, hmax = "", 44, 22, 300, 120
    for i, (y, c) in enumerate(ys.items()):
        bh = max(2, c / top * hmax)
        x = i * (bw + gap)
        last = i == n - 1
        bars += f"""
  <rect x="{x}" y="{base-bh:.1f}" width="{bw}" height="{bh:.1f}" fill="{TEXT if last else '#3a3a3a'}"/>
  <text x="{x}" y="{base-bh-10:.1f}" font-family="{MONO}" font-size="12" fill="{TEXT if last else DIM}">{fmt(c)}</text>
  <text x="{x}" y="{base+22}" font-family="{MONO}" font-size="12" fill="{DIM}">{y}</text>"""
    langs = ""
    for i, (name, pct, _) in enumerate(d["langs"]):
        y = 64 + i * 42
        langs += f"""
  <text x="660" y="{y}" font-family="{SANS}" font-size="17" fill="{TEXT}">{escape(name)}</text>
  <text x="1200" y="{y}" text-anchor="end" font-family="{MONO}" font-size="13" fill="{DIM}">{pct:.1f}%</text>
  <rect x="660" y="{y+12}" width="540" height="1" fill="{LINE}"/>
  <rect x="660" y="{y+11}" width="{max(3, 540 * pct / 100):.1f}" height="3" fill="{TEXT}"/>"""
    body = f"""
  <text x="0" y="26" font-family="{MONO}" font-size="12" fill="{DIM}" letter-spacing="2">CONTRIBUTIONS / YEAR</text>
  <text x="-3" y="104" font-family="{SANS}" font-size="72" font-weight="700" fill="{TEXT}" letter-spacing="-3">{fmt(d['lifetime'])}</text>
  <text x="0" y="136" font-family="{MONO}" font-size="13" fill="{DIM}">since {min(ys)} · {d['active']} active days · {d['streak']}-day streak</text>
  {bars}
  <line x1="620.5" y1="0" x2="620.5" y2="{h}" stroke="{LINE}"/>
  <text x="660" y="26" font-family="{MONO}" font-size="12" fill="{DIM}" letter-spacing="2">LANGUAGES / ALL {d['repos']} REPOS</text>
  {langs}"""
    return plain(w, h, body)


TOOLS = [
    ("Languages", [("TypeScript", "typescript"), ("JavaScript", "javascript"), ("Python", "python"), ("Kotlin", "kotlin"), ("Java", "java")]),
    ("Frontend", [("Next.js", "nextjs"), ("React", "react"), ("Redux", "redux"), ("Tailwind CSS", "tailwindcss"), ("Vite", "vitejs")]),
    ("Backend", [("Node.js", "nodejs"), ("Express", "express"), ("PostgreSQL", "postgresql"), ("MongoDB", "mongodb"), ("Redis", "redis")]),
    ("Cloud & DevOps", [("Docker", "docker"), ("AWS", "amazonwebservices"), ("Google Cloud", "googlecloud"), ("Vercel", "vercel"), ("GitHub Actions", "githubactions")]),
]
LOGOS = ROOT / "logos"


def logo_uri(name):
    return "data:image/svg+xml;base64," + base64.b64encode((LOGOS / f"{name}.svg").read_bytes()).decode()


def tools():
    w, h = 1200, 440
    cols = ""
    for c, (head, items) in enumerate(TOOLS):
        x = c * 310
        cols += f'<text x="{x}" y="22" font-family="{MONO}" font-size="12" fill="{DIM}" letter-spacing="2">{escape(head.upper())}</text>'
        cols += f'<line x1="{x}" y1="38.5" x2="{x+280}" y2="38.5" stroke="{LINE}"/>'
        for i, (label, key) in enumerate(items):
            y = 62 + i * 74
            cols += f"""<rect x="{x}" y="{y}" width="54" height="54" rx="13" fill="#ffffff"/>
  <image href="{logo_uri(key)}" x="{x+11}" y="{y+11}" width="32" height="32" preserveAspectRatio="xMidYMid meet"/>
  <text x="{x+72}" y="{y+34}" font-family="{SANS}" font-size="19" font-weight="500" fill="{TEXT}">{escape(label)}</text>"""
    return plain(w, h, cols)


LINKS = [
    ("linkedin", "LinkedIn"),
    ("email", "Email"),
    ("resume", "Résumé"),
]


def link(label):
    w, h = 170, 40
    body = f"""
  <text x="0" y="26" font-family="{SANS}" font-size="18" font-weight="600" fill="{TEXT}" text-decoration="underline">{escape(label)}<tspan dx="8" font-weight="400" fill="{DIM}" text-decoration="none">↗</tspan></text>"""
    return plain(w, h, body)


OSS = [
    ("leetcode", "leetcode-api-docker", "Self-hostable LeetCode data API", "TypeScript · Docker"),
    ("passwordless", "passwordless-auth", "Magic-link and JWT authentication", "Node · Express"),
    ("mentorship", "devsunite_mentorship_api", "Mentorship booking API", "TypeScript · Node"),
    ("cryptoniks", "CryptoNiks", "Crypto market dashboard", "React · Chart.js"),
]


def oss(i, name, desc, stack):
    w, h = 1200, 76
    body = f"""
  <text x="0" y="44" font-family="{MONO}" font-size="13" fill="{DIM}">{i:02d}</text>
  <text x="80" y="45" font-family="{MONO}" font-size="19" font-weight="700" fill="{TEXT}">{escape(name)}</text>
  <text x="520" y="45" font-family="{SANS}" font-size="16" fill="{MUTED}">{escape(desc)}</text>
  <text x="1160" y="45" text-anchor="end" font-family="{MONO}" font-size="13" fill="{DIM}">{escape(stack)}</text>
  <text x="1200" y="45" text-anchor="end" font-family="{SANS}" font-size="18" fill="{TEXT}">↗</text>
  <line x1="0" y1="75.5" x2="1200" y2="75.5" stroke="{LINE}"/>"""
    return plain(w, h, body)


def contact():
    w, h = 1200, 460
    iw = 353
    body = f"""
  {image_panel("bottom.jpg", w - iw, 0, iw, h, "left")}
  <text x="64" y="120" font-family="{TYPE}" font-size="18" fill="{PINK2}">GET IN TOUCH</text>
  <text x="60" y="190" font-family="{SANS}" font-size="52" font-weight="800" fill="{TEXT}" letter-spacing="-2">Let&apos;s build something</text>
  <text x="60" y="248" font-family="{SANS}" font-size="52" font-weight="800" fill="url(#pink)" letter-spacing="-2">worth shipping.</text>
  <text x="64" y="300" font-family="{SANS}" font-size="18" fill="{MUTED}">Open to collaborations, freelance builds and interesting problems.</text>
  <g font-family="{TYPE}" font-size="15" fill="{DIM}">
    <text x="64" y="352"><tspan fill="{PINK}">mail  </tspan>nikhiltomar2690@gmail.com</text>
    <text x="64" y="376"><tspan fill="{PINK}">web   </tspan>linkedin.com/in/nikhil-tomar-686a3921b</text>
  </g>
  <text x="64" y="424" font-family="{MONO}" font-size="11" fill="{DIM}" fill-opacity=".8">updated {dt.date.today():%b %d, %Y} · drawn from live GitHub data</text>"""
    return frame(w, h, body, glow=False)


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    for old in OUT.glob("*"):
        old.unlink()
    d = fetch()
    (OUT / "hero.svg").write_text(hero(d))
    (OUT / "projects.svg").write_text(projects())
    (OUT / "numbers.svg").write_text(stats(d))
    (OUT / "skills.svg").write_text(tools())
    (OUT / "contact.svg").write_text(contact())
    for s in SECTIONS:
        (OUT / f"h-{s[0]}.svg").write_text(section(*s))
    for k, label in LINKS:
        (OUT / f"link-{k}.svg").write_text(link(label))
    for i, (k, n, de, st) in enumerate(OSS, 1):
        (OUT / f"repo-{k}.svg").write_text(oss(i, n, de, st))
    print(json.dumps({k: v for k, v in d.items() if k != "langs"}))


if __name__ == "__main__":
    main()
