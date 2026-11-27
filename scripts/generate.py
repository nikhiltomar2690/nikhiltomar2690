#!/usr/bin/env python3
"""Generate the profile SVGs in a 'domain expansion' style: monochrome ink,
crimson seals, rotating domain rings, an adaptation wheel and cleave slashes.

All artwork is original vector drawing. Live numbers come from the GitHub
GraphQL API, private repositories included, using GH_TOKEN (`repo` + `read:user`).
"""
import collections
import datetime as dt
import json
import math
import os
import pathlib
import urllib.request
from html import escape

OUT = pathlib.Path(os.environ.get("OUT_DIR") or pathlib.Path(__file__).resolve().parent.parent / "assets")
TOKEN = os.environ["GH_TOKEN"]

SANS = "Inter, -apple-system, BlinkMacSystemFont, 'Segoe UI', Helvetica, Arial, sans-serif"
MONO = "ui-monospace, 'SF Mono', SFMono-Regular, Menlo, Consolas, monospace"
JP = "'Hiragino Mincho ProN', 'Yu Mincho', YuMincho, 'Noto Serif JP', 'Noto Serif CJK JP', 'MS Mincho', serif"
BG = "#050505"
CARD = "#0b0b0c"
TEXT = "#f5f5f4"
MUTED = "#a8a29e"
DIM = "#6b6763"
RED = "#e11d2a"
RED_DIM = "#7f1d1d"
GREYS = ["#f5f5f4", "#d6d3d1", "#a8a29e", "#78716c", "#57534e", "#44403c"]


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
    first_year = int(gql("query{viewer{createdAt}}")["createdAt"][:4])
    years = list(range(first_year, now.year + 1))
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
        "active_days": sum(1 for d in days if d),
        "streak": streak,
        "langs": [(k, s * 100 / total, GREYS[i]) for i, (k, s) in enumerate(langs.most_common(6))],
    }


def fmt(n):
    return f"{n:,}"


# ---------------------------------------------------------------- primitives

def frame(w, h, body, rx=18):
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" fill="none">
<defs>
  <pattern id="grain" width="4" height="4" patternUnits="userSpaceOnUse"><rect width="1" height="1" fill="#fff" fill-opacity=".035"/></pattern>
  <radialGradient id="voidglow" cx=".5" cy=".5" r=".5"><stop offset="0" stop-color="#fff" stop-opacity=".10"/><stop offset="1" stop-color="#fff" stop-opacity="0"/></radialGradient>
  <radialGradient id="bloodglow" cx=".5" cy=".5" r=".5"><stop offset="0" stop-color="{RED}" stop-opacity=".22"/><stop offset="1" stop-color="{RED}" stop-opacity="0"/></radialGradient>
  <linearGradient id="silver" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#ffffff"/><stop offset="1" stop-color="#8a8580"/></linearGradient>
  <linearGradient id="edge" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#fff" stop-opacity=".18"/><stop offset=".5" stop-color="#fff" stop-opacity=".04"/><stop offset="1" stop-color="{RED}" stop-opacity=".35"/></linearGradient>
  <clipPath id="clip"><rect width="{w}" height="{h}" rx="{rx}"/></clipPath>
</defs>
<g clip-path="url(#clip)">
  <rect width="{w}" height="{h}" fill="{BG}"/>
  <rect width="{w}" height="{h}" fill="url(#grain)"/>
{body}
</g>
<rect x=".5" y=".5" width="{w-1}" height="{h-1}" rx="{rx-.5}" stroke="url(#edge)"/>
</svg>
"""


def seal(x, y, size, kanji, rot=-4):
    """Red hanko stamp with white kanji (1 or 2 characters)."""
    fs = size * (0.62 if len(kanji) == 1 else 0.40)
    if len(kanji) == 1:
        glyphs = f'<text x="{size/2}" y="{size*0.72}" text-anchor="middle" font-family="{JP}" font-size="{fs:.0f}" font-weight="700" fill="{BG}">{kanji}</text>'
    else:
        glyphs = (f'<text x="{size/2}" y="{size*0.46}" text-anchor="middle" font-family="{JP}" font-size="{fs:.0f}" font-weight="700" fill="{BG}">{kanji[0]}</text>'
                  f'<text x="{size/2}" y="{size*0.88}" text-anchor="middle" font-family="{JP}" font-size="{fs:.0f}" font-weight="700" fill="{BG}">{kanji[1]}</text>')
    return f"""<g transform="translate({x},{y}) rotate({rot} {size/2} {size/2})">
    <rect width="{size}" height="{size}" rx="{size*0.12:.1f}" fill="{RED}"/>
    <rect x="3" y="3" width="{size-6}" height="{size-6}" rx="{size*0.08:.1f}" stroke="{BG}" stroke-opacity=".55" stroke-width="1.2"/>
    {glyphs}
  </g>"""


def wheel(cx, cy, r, spin=True):
    """Original 8-spoke adaptation wheel that clicks round in 45° steps."""
    spokes = ""
    for i in range(8):
        a = math.radians(i * 45)
        x1, y1 = cx + math.cos(a) * r * 0.32, cy + math.sin(a) * r * 0.32
        x2, y2 = cx + math.cos(a) * r * 1.08, cy + math.sin(a) * r * 1.08
        kx, ky = cx + math.cos(a) * r * 1.22, cy + math.sin(a) * r * 1.22
        spokes += (f'<line x1="{x1:.1f}" y1="{y1:.1f}" x2="{x2:.1f}" y2="{y2:.1f}" stroke="#d6d3d1" stroke-width="5" stroke-linecap="round"/>'
                   f'<circle cx="{kx:.1f}" cy="{ky:.1f}" r="{r*0.09:.1f}" fill="{BG}" stroke="url(#silver)" stroke-width="3"/>')
    vals = ";".join(f"{a} {cx} {cy};{a} {cx} {cy};{a+45} {cx} {cy}" for a in range(0, 360, 45))
    keys = ";".join(f"{i/8:.4f};{(i+0.8)/8:.4f};{(i+1)/8:.4f}" for i in range(8))
    anim = (f'<animateTransform attributeName="transform" type="rotate" values="{vals}" keyTimes="{keys}" dur="16s" repeatCount="indefinite"/>'
            if spin else "")
    return f"""<g>
    {anim}
    <circle cx="{cx}" cy="{cy}" r="{r}" stroke="url(#silver)" stroke-width="6"/>
    <circle cx="{cx}" cy="{cy}" r="{r*0.86:.1f}" stroke="#fff" stroke-opacity=".25" stroke-width="1.2"/>
    {spokes}
    <circle cx="{cx}" cy="{cy}" r="{r*0.3:.1f}" fill="{BG}" stroke="url(#silver)" stroke-width="5"/>
    <circle cx="{cx}" cy="{cy}" r="{r*0.12:.1f}" fill="{RED}"/>
  </g>"""


def domain_rings(cx, cy, radii, dur=60):
    rings = ""
    for i, r in enumerate(radii):
        d = "0 " + f"{cx} {cy}"
        to = f"{360 if i % 2 == 0 else -360} {cx} {cy}"
        dash = f'{3 + i*2} {10 + i*4}'
        rings += f"""<circle cx="{cx}" cy="{cy}" r="{r}" stroke="#fff" stroke-opacity="{0.16 - i*0.025:.3f}" stroke-dasharray="{dash}">
      <animateTransform attributeName="transform" type="rotate" from="{d}" to="{to}" dur="{dur + i*25}s" repeatCount="indefinite"/></circle>"""
    return rings


def cleave(x, y, length, angle, delay, width=2):
    a = math.radians(angle)
    x2, y2 = x + math.cos(a) * length, y + math.sin(a) * length
    return f"""<line x1="{x}" y1="{y}" x2="{x2:.1f}" y2="{y2:.1f}" stroke="{RED}" stroke-width="{width}" stroke-linecap="round" stroke-dasharray="{length}" stroke-dashoffset="{length}" opacity=".9">
      <animate attributeName="stroke-dashoffset" values="{length};0;0;{-length}" keyTimes="0;.08;.85;1" dur="7s" begin="{delay}s" repeatCount="indefinite"/></line>"""


# ---------------------------------------------------------------- cards

def hero(d):
    w, h = 1200, 520
    metrics = [
        (fmt(d["lifetime"]), "呪力", "LIFETIME CONTRIBUTIONS"),
        (fmt(d["last_year"]), "今年", "IN THE LAST YEAR"),
        (fmt(d["prs"]), "術", "PULL REQUESTS"),
        (str(d["repos"]), "蔵", "REPOSITORIES"),
        (f"{d['langs'][0][1]:.0f}%", "型", d["langs"][0][0].upper()),
    ]
    mx = ""
    for i, (v, k, l) in enumerate(metrics):
        x = 64 + i * 214
        mx += f"""<g transform="translate({x},430)">
      <rect x="0" y="-34" width="2" height="54" fill="{RED if i == 0 else '#ffffff'}" fill-opacity="{1 if i == 0 else .15}"/>
      <text x="14" y="-12" font-family="{JP}" font-size="12" fill="{RED}">{k}</text>
      <text x="14" y="16" font-family="{SANS}" font-size="30" font-weight="600" fill="{TEXT}" letter-spacing="-.5">{v}</text>
      <text x="14" y="38" font-family="{SANS}" font-size="10.5" font-weight="500" fill="{DIM}" letter-spacing="1.8">{l}</text>
    </g>"""
    body = f"""
  <!-- infinite void: background kanji + domain rings -->
  <ellipse cx="930" cy="200" rx="380" ry="320" fill="url(#voidglow)"/>
  <text x="1170" y="120" font-family="{JP}" font-size="150" font-weight="700" fill="#fff" fill-opacity=".035" writing-mode="tb">無量空処</text>
  {domain_rings(930, 205, [150, 190, 235, 285])}
  {wheel(930, 205, 104)}
  <text x="930" y="372" text-anchor="middle" font-family="{MONO}" font-size="11" fill="{DIM}" letter-spacing="3">ADAPTING · 適応
    <animate attributeName="fill-opacity" values="1;.35;1" dur="2s" repeatCount="indefinite"/></text>

  <!-- cleave -->
  {cleave(690, 70, 220, 28, 0.3)}
  {cleave(716, 52, 170, 28, 0.45, 1.2)}
  {cleave(1050, 300, 160, 205, 3.2, 1.6)}

  <!-- title block -->
  {seal(64, 56, 54, "領域")}
  <text x="134" y="78" font-family="{SANS}" font-size="12" font-weight="600" fill="{TEXT}" letter-spacing="4">DOMAIN EXPANSION</text>
  <text x="134" y="102" font-family="{JP}" font-size="15" fill="{MUTED}" letter-spacing="2">領域展開 · フルスタック</text>

  <text x="60" y="200" font-family="{SANS}" font-size="80" font-weight="800" fill="{TEXT}" letter-spacing="-3.5">Nikhil Tomar</text>
  <text x="64" y="246" font-family="{SANS}" font-size="21" fill="{MUTED}">Special-grade full-stack engineer.</text>
  <text x="64" y="276" font-family="{SANS}" font-size="21" fill="{MUTED}">I build <tspan fill="{TEXT}" font-weight="600">AI products that adapt</tspan> — and ship them.</text>
  <g font-family="{MONO}" font-size="12.5" fill="{DIM}">
    <text x="64" y="324"><tspan fill="{RED}">術式</tspan>  TypeScript · Next.js · Node · Python · Kotlin · LLM agents</text>
    <text x="64" y="348"><tspan fill="{RED}">状態</tspan>  building DevsUnite<tspan fill="{TEXT}"> ▍<animate attributeName="opacity" values="1;0;1" dur="1s" repeatCount="indefinite"/></tspan></text>
  </g>

  <line x1="64" y1="384" x2="1136" y2="384" stroke="#fff" stroke-opacity=".08"/>
  <line x1="64" y1="384" x2="300" y2="384" stroke="{RED}" stroke-opacity=".8"/>
  {mx}"""
    return frame(w, h, body)


SECTIONS = [
    ("techniques", "壱", "術式", "Cursed Techniques", "what I'm building"),
    ("energy", "弐", "呪力", "Cursed Energy", "output, public + private"),
    ("tools", "参", "呪具", "Cursed Tools", "the inventory I carry"),
    ("vows", "肆", "縛り", "Binding Vows", "open source I've sworn to"),
]


def section(key, num, kanji, title, sub):
    w, h = 1200, 96
    body = f"""
  {seal(28, 22, 52, kanji[:2] if len(kanji) > 1 else kanji, rot=-3)}
  <text x="100" y="52" font-family="{SANS}" font-size="28" font-weight="700" fill="{TEXT}" letter-spacing="-.8">{escape(title)}</text>
  <text x="100" y="76" font-family="{MONO}" font-size="12" fill="{DIM}" letter-spacing="1">{escape(sub)}</text>
  <line x1="520" y1="48" x2="1080" y2="48" stroke="#fff" stroke-opacity=".08"/>
  <line x1="520" y1="48" x2="600" y2="48" stroke="{RED}" stroke-opacity=".7">
    <animate attributeName="x2" values="520;1080;520" dur="9s" repeatCount="indefinite"/></line>
  <text x="1164" y="64" text-anchor="end" font-family="{JP}" font-size="40" font-weight="700" fill="#fff" fill-opacity=".14">{num}</text>"""
    return frame(w, h, body, rx=14)


PROJECTS = [
    ("hiring", "選", "SPECIAL GRADE", "DevsUnite Hiring", "Technique: Talent Sourcing",
     ["Describe a role in one line — agents source", "candidates, check them against the brief,", "and run outreach, screening and interviews."],
     ["TypeScript", "Postgres", "LLM agents"]),
    ("platform", "結", "SPECIAL GRADE", "DevsUnite", "Technique: Community Binding",
     ["Jobs, mentorship and learning roadmaps", "for developers — plus the dashboards and", "APIs that run the whole ecosystem."],
     ["Next.js", "TypeScript", "Node.js"]),
    ("fitvoice", "声", "GRADE 1", "FitVoice", "Technique: Voice Command",
     ["Talk to log workouts and meals; LLMs turn", "speech into structured data. Health Connect", "steps, all stored on-device."],
     ["Android", "TypeScript", "OpenRouter"]),
    ("jobsniper", "狙", "GRADE 1", "JobSniper", "Technique: Precision Hunt",
     ["Scrapes, dedupes and ranks openings across", "job boards so the right roles surface first.", "Dockerised and schedule-driven."],
     ["Python", "Docker", "Scraping"]),
]


def project(p):
    key, kanji, grade, title, tech, lines, tags = p
    w, h = 590, 260
    tag_svg, tx = "", 32
    for t in tags:
        tw = 16 + len(t) * 7.4
        tag_svg += f"""<rect x="{tx}" y="206" width="{tw:.0f}" height="26" rx="4" fill="#fff" fill-opacity=".04" stroke="#fff" stroke-opacity=".1"/>
    <text x="{tx + tw/2:.0f}" y="223" text-anchor="middle" font-family="{MONO}" font-size="12" fill="{MUTED}">{escape(t)}</text>"""
        tx += tw + 8
    desc = "".join(
        f'<text x="32" y="{132 + i*24}" font-family="{SANS}" font-size="15" fill="{MUTED}">{escape(l)}</text>'
        for i, l in enumerate(lines)
    )
    gw = 14 + len(grade) * 7.2
    body = f"""
  <ellipse cx="520" cy="60" rx="200" ry="150" fill="url(#bloodglow)" opacity=".7"/>
  <text x="566" y="236" text-anchor="end" font-family="{JP}" font-size="190" font-weight="700" fill="#fff" fill-opacity=".045">{kanji}</text>
  {cleave(400, 26, 150, 32, 1.5 + len(title) * 0.1, 1.2)}
  {seal(32, 30, 40, kanji, rot=-5)}
  <text x="86" y="52" font-family="{SANS}" font-size="24" font-weight="700" fill="{TEXT}" letter-spacing="-.6">{escape(title)}</text>
  <text x="86" y="74" font-family="{MONO}" font-size="12" fill="{RED}">{escape(tech)}</text>
  <rect x="{558-gw:.0f}" y="32" width="{gw:.0f}" height="22" rx="3" stroke="{RED}" stroke-opacity=".7"/>
  <text x="{558-gw/2:.0f}" y="47" text-anchor="middle" font-family="{MONO}" font-size="10.5" fill="{RED}" letter-spacing="1.2">{grade}</text>
  {desc}
  {tag_svg}"""
    return frame(w, h, body)


def stats(d):
    w, h = 1200, 360
    ys = d["per_year"]
    top = max(ys.values()) or 1
    n = len(ys)
    bw, gap, base, hmax = 64, 26, 300, 120
    bars = ""
    for i, (y, c) in enumerate(ys.items()):
        bh = max(4, c / top * hmax)
        x = 64 + i * (bw + gap)
        last = i == n - 1
        delay = 0.15 * i
        bars += f"""
    <rect x="{x}" y="{base}" width="{bw}" height="0" rx="3" fill="{RED if last else '#2a2725'}">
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
        seg += f'<rect x="{cx:.1f}" y="122" width="{max(sw, 2):.1f}" height="10" fill="{col}"/>'
        cx += sw
    legend = ""
    for i, (name, pct, col) in enumerate(d["langs"]):
        lxp = lx + (i % 2) * 230
        lyp = 172 + (i // 2) * 36
        legend += f"""<rect x="{lxp}" y="{lyp-10}" width="10" height="10" rx="2" fill="{col}"/>
    <text x="{lxp+20}" y="{lyp}" font-family="{SANS}" font-size="14" fill="{TEXT}">{escape(name)}</text>
    <text x="{lxp+200}" y="{lyp}" text-anchor="end" font-family="{MONO}" font-size="13" fill="{DIM}">{pct:.1f}%</text>"""
    body = f"""
  <defs><clipPath id="lang"><rect x="{lx}" y="122" width="{lw}" height="10" rx="5"/></clipPath></defs>
  <text x="64" y="64" font-family="{SANS}" font-size="12" font-weight="600" fill="{DIM}" letter-spacing="2.4">CURSED ENERGY OUTPUT <tspan font-family="{JP}" fill="{RED}" letter-spacing="0">呪力</tspan></text>
  <text x="64" y="94" font-family="{SANS}" font-size="15" fill="{MUTED}">Contributions by year · <tspan fill="{TEXT}" font-weight="600">{d['active_days']}</tspan> active days · streak <tspan fill="{TEXT}" font-weight="600">{d['streak']}d</tspan></text>
  {bars}
  <line x1="640" y1="48" x2="640" y2="320" stroke="#fff" stroke-opacity=".06"/>
  <text x="{lx}" y="64" font-family="{SANS}" font-size="12" font-weight="600" fill="{DIM}" letter-spacing="2.4">INNATE TECHNIQUES <tspan font-family="{JP}" fill="{RED}" letter-spacing="0">生得術式</tspan></text>
  <text x="{lx}" y="94" font-family="{SANS}" font-size="15" fill="{MUTED}">Languages by code size across {d['repos']} repositories</text>
  <g clip-path="url(#lang)">{seg}</g>
  {legend}"""
    return frame(w, h, body)


TOOLS = [
    ("Languages", ["TypeScript", "JavaScript", "Python", "Kotlin", "Java", "C++"]),
    ("Frontend", ["Next.js", "React", "Redux", "Tailwind", "MUI", "Vite"]),
    ("Backend", ["Node.js", "Express", "PostgreSQL", "MongoDB", "Redis", "Prisma"]),
    ("AI + Infra", ["LLM agents", "OpenRouter", "Docker", "AWS", "GCP", "Vercel"]),
]


def tools():
    w, h = 1200, 300
    rows = ""
    for r, (label, items) in enumerate(TOOLS):
        y = 52 + r * 58
        rows += f'<text x="48" y="{y+20}" font-family="{MONO}" font-size="11" fill="{DIM}" letter-spacing="1.8">{label.upper()}</text>'
        x = 200
        for t in items:
            tw = 28 + len(t) * 8.2
            rows += f"""<rect x="{x}" y="{y}" width="{tw:.0f}" height="32" rx="4" fill="#fff" fill-opacity=".035" stroke="#fff" stroke-opacity=".1"/>
    <rect x="{x}" y="{y}" width="3" height="32" fill="{RED}" fill-opacity=".85"/>
    <text x="{x + tw/2 + 1:.0f}" y="{y+21}" text-anchor="middle" font-family="{SANS}" font-size="14" fill="{TEXT}">{escape(t)}</text>"""
            x += tw + 10
    body = f"""
  <ellipse cx="1120" cy="300" rx="260" ry="180" fill="url(#bloodglow)" opacity=".6"/>
  <text x="1170" y="270" text-anchor="end" font-family="{JP}" font-size="200" font-weight="700" fill="#fff" fill-opacity=".04">呪具</text>
  {rows}"""
    return frame(w, h, body)


LINKS = [
    ("linkedin", "LinkedIn", "in/nikhil-tomar"),
    ("email", "Email", "nikhiltomar2690@gmail"),
    ("resume", "Résumé", "view experience"),
]


def button(key, label, hint):
    w, h = 220, 56
    body = f"""
  {seal(14, 13, 30, label[0], rot=-4)}
  <text x="56" y="25" font-family="{SANS}" font-size="15" font-weight="600" fill="{TEXT}">{escape(label)}</text>
  <text x="56" y="42" font-family="{MONO}" font-size="10.5" fill="{DIM}">{escape(hint)}</text>
  <text x="200" y="34" text-anchor="end" font-family="{SANS}" font-size="16" fill="{RED}">↗</text>"""
    return frame(w, h, body, rx=12)


OSS = [
    ("leetcode", "leetcode-api-docker", "Self-hostable LeetCode data API", "TypeScript · Docker"),
    ("passwordless", "passwordless-auth", "Magic-link + JWT auth flow", "Node · Express · JWT"),
    ("mentorship", "devsunite_mentorship_api", "Mentorship booking API", "TypeScript · Node"),
    ("cryptoniks", "CryptoNiks", "Crypto market dashboard", "React · Chart.js"),
]


def oss(key, name, desc, stack):
    w, h = 590, 116
    body = f"""
  <text x="566" y="104" text-anchor="end" font-family="{JP}" font-size="90" font-weight="700" fill="#fff" fill-opacity=".04">縛</text>
  <rect x="0" y="0" width="3" height="{h}" fill="{RED}"/>
  <text x="28" y="44" font-family="{MONO}" font-size="16" font-weight="600" fill="{TEXT}">{escape(name)}</text>
  <text x="28" y="72" font-family="{SANS}" font-size="14" fill="{MUTED}">{escape(desc)}</text>
  <text x="28" y="94" font-family="{MONO}" font-size="11" fill="{DIM}">{escape(stack)}</text>
  <text x="560" y="46" text-anchor="end" font-family="{SANS}" font-size="18" fill="{RED}">↗</text>"""
    return frame(w, h, body, rx=12)


def footer():
    w, h = 1200, 170
    body = f"""
  <ellipse cx="600" cy="180" rx="420" ry="120" fill="url(#bloodglow)"/>
  {domain_rings(600, 85, [60, 90], dur=40)}
  <text x="600" y="72" text-anchor="middle" font-family="{JP}" font-size="26" font-weight="700" fill="{TEXT}" letter-spacing="10">天上天下唯我独尊</text>
  <text x="600" y="108" text-anchor="middle" font-family="{SANS}" font-size="18" fill="{MUTED}" font-style="italic">Throughout heaven and earth, I alone ship to production.</text>
  <text x="600" y="140" text-anchor="middle" font-family="{MONO}" font-size="11" fill="{DIM}" letter-spacing="1">updated {dt.date.today():%b %d, %Y} · drawn from live GitHub data</text>
  {cleave(160, 30, 120, 25, 0.5, 1.4)}
  {cleave(1040, 30, 120, 155, 1.2, 1.4)}"""
    return frame(w, h, body)


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    for old in OUT.glob("*.svg"):
        old.unlink()
    d = fetch()
    (OUT / "hero.svg").write_text(hero(d))
    (OUT / "stats.svg").write_text(stats(d))
    (OUT / "tools.svg").write_text(tools())
    (OUT / "footer.svg").write_text(footer())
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
