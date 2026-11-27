#!/usr/bin/env python3
"""Generate the custom profile SVGs (hero, stats, project cards, footer).

Reads live data from the GitHub GraphQL API, private repositories included,
using the token in GH_TOKEN (needs `repo` + `read:user`). Writes to assets/.
"""
import collections
import datetime as dt
import json
import os
import pathlib
import urllib.request
from html import escape

OUT = pathlib.Path(os.environ.get("OUT_DIR") or pathlib.Path(__file__).resolve().parent.parent / "assets")
TOKEN = os.environ["GH_TOKEN"]

SANS = "Inter, -apple-system, BlinkMacSystemFont, 'Segoe UI', Helvetica, Arial, sans-serif"
MONO = "ui-monospace, 'SF Mono', SFMono-Regular, Menlo, Consolas, monospace"
BG = "#09090b"
CARD = "#0f0f12"
LINE = "#1f1f24"
TEXT = "#fafafa"
MUTED = "#a1a1aa"
DIM = "#71717a"
PALETTES = {
    "emerald": ("#34d399", "#22d3ee"),
    "amber": ("#fbbf24", "#f97316"),
    "ice": ("#60a5fa", "#a5f3fc"),
    "silver": ("#f4f4f5", "#71717a"),
    "violet": ("#a78bfa", "#22d3ee"),
}
PALETTE = os.environ.get("PALETTE", "silver")
A1, A2 = PALETTES[PALETTE]
MONO_RAMP = ["#f4f4f5", "#d4d4d8", "#a1a1aa", "#71717a", "#52525b", "#3f3f46"]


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
    v = gql("query{viewer{createdAt}}")
    first_year = int(v["createdAt"][:4])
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
        "{edges{size node{name color}}}}}"
        "pullRequests{totalCount} "
        "cal: contributionsCollection{contributionCalendar{totalContributions "
        "weeks{contributionDays{contributionCount}}}} " + parts + "}}"
    )
    per_year = {y: v[f"y{y}"]["contributionCalendar"]["totalContributions"] for y in years}
    langs, colors = collections.Counter(), {}
    for n in v["repositories"]["nodes"]:
        if n["isFork"]:
            continue
        for e in n["languages"]["edges"]:
            langs[e["node"]["name"]] += e["size"]
            colors[e["node"]["name"]] = e["node"]["color"] or "#8b949e"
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
        "langs": [
            (k, s * 100 / total, MONO_RAMP[i] if PALETTE == "silver" else colors[k])
            for i, (k, s) in enumerate(langs.most_common(6))
        ],
    }


def fmt(n):
    return f"{n:,}"


def defs():
    return f"""
  <linearGradient id="acc" x1="0" y1="0" x2="1" y2="0">
    <stop offset="0" stop-color="{A1}"/><stop offset="1" stop-color="{A2}"/>
  </linearGradient>
  <radialGradient id="glowV"><stop offset="0" stop-color="{A1}" stop-opacity=".55"/><stop offset="1" stop-color="{A1}" stop-opacity="0"/></radialGradient>
  <radialGradient id="glowC"><stop offset="0" stop-color="{A2}" stop-opacity=".35"/><stop offset="1" stop-color="{A2}" stop-opacity="0"/></radialGradient>
  <pattern id="dots" width="22" height="22" patternUnits="userSpaceOnUse"><circle cx="1" cy="1" r="1" fill="#fff" fill-opacity=".09"/></pattern>
  <radialGradient id="fade" cx=".7" cy=".3" r=".8"><stop offset="0" stop-color="#fff"/><stop offset="1" stop-color="#fff" stop-opacity="0"/></radialGradient>
  <mask id="dotmask"><rect width="100%" height="100%" fill="url(#fade)"/></mask>
  <linearGradient id="edge" x1="0" y1="0" x2="1" y2="1">
    <stop offset="0" stop-color="#fff" stop-opacity=".16"/><stop offset=".5" stop-color="#fff" stop-opacity=".04"/><stop offset="1" stop-color="#fff" stop-opacity=".12"/>
  </linearGradient>"""


def frame(w, h, body, glow=True, strength=1.0):
    glows = ""
    if glow:
        glows = f"""
  <ellipse cx="{w*0.82:.0f}" cy="0" rx="{w*0.32:.0f}" ry="{h*0.75:.0f}" fill="url(#glowV)" opacity="{strength}">
    <animate attributeName="cx" values="{w*0.82:.0f};{w*0.72:.0f};{w*0.82:.0f}" dur="14s" repeatCount="indefinite"/>
  </ellipse>
  <ellipse cx="{w*0.98:.0f}" cy="{h:.0f}" rx="{w*0.25:.0f}" ry="{h*0.6:.0f}" fill="url(#glowC)" opacity="{strength}">
    <animate attributeName="cy" values="{h};{h*0.85:.0f};{h}" dur="11s" repeatCount="indefinite"/>
  </ellipse>"""
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" fill="none">
<defs>{defs()}
  <clipPath id="clip"><rect width="{w}" height="{h}" rx="20"/></clipPath>
</defs>
<g clip-path="url(#clip)">
  <rect width="{w}" height="{h}" fill="{BG}"/>
  <rect width="{w}" height="{h}" fill="url(#dots)" mask="url(#dotmask)"/>{glows}
{body}
</g>
<rect x=".5" y=".5" width="{w-1}" height="{h-1}" rx="19.5" stroke="url(#edge)"/>
</svg>
"""


def hero(d):
    w, h = 1200, 460
    metrics = [
        (fmt(d["lifetime"]), "LIFETIME CONTRIBUTIONS"),
        (fmt(d["last_year"]), "IN THE LAST YEAR"),
        (fmt(d["prs"]), "PULL REQUESTS"),
        (str(d["repos"]), "REPOSITORIES"),
        (f"{d['langs'][0][1]:.0f}%", d["langs"][0][0].upper()),
    ]
    mx = "".join(
        f"""<g transform="translate({64 + i*218},382)">
      <text y="0" font-family="{SANS}" font-size="30" font-weight="600" fill="{TEXT}" letter-spacing="-.5">{v}</text>
      <text y="26" font-family="{SANS}" font-size="11" font-weight="500" fill="{DIM}" letter-spacing="1.6">{l}</text>
    </g>"""
        for i, (v, l) in enumerate(metrics)
    )
    term = [
        ("$", "whoami", A1),
        ("", "nikhil · full-stack + AI engineer", MUTED),
        ("$", "cat ./now.md", A1),
        ("→", "AI hiring agents @ DevsUnite", TEXT),
        ("→", "voice-first fitness app", TEXT),
        ("→", "content automation pipelines", TEXT),
    ]
    tl = ""
    for i, (p, t, c) in enumerate(term):
        y = 128 + i * 28
        begin = 0.4 + i * 0.45
        pre = f'<tspan fill="{A2 if p == "→" else DIM}">{p}</tspan> ' if p else "  "
        tl += f"""<text x="790" y="{y}" font-family="{MONO}" font-size="14" fill="{c}" opacity="0">{pre}{escape(t)}
      <animate attributeName="opacity" from="0" to="1" begin="{begin}s" dur=".35s" fill="freeze"/></text>"""
    cursor_y = 128 + len(term) * 28
    body = f"""
  <!-- status pill -->
  <g transform="translate(64,58)">
    <rect width="252" height="30" rx="15" fill="#ffffff" fill-opacity=".04" stroke="#ffffff" stroke-opacity=".1"/>
    <circle cx="18" cy="15" r="4" fill="#22c55e"/>
    <circle cx="18" cy="15" r="4" fill="#22c55e" opacity=".6">
      <animate attributeName="r" values="4;9;4" dur="2.4s" repeatCount="indefinite"/>
      <animate attributeName="opacity" values=".6;0;.6" dur="2.4s" repeatCount="indefinite"/>
    </circle>
    <text x="32" y="20" font-family="{SANS}" font-size="13" font-weight="500" fill="{MUTED}">Building DevsUnite · Open to collab</text>
  </g>

  <text x="60" y="176" font-family="{SANS}" font-size="74" font-weight="700" fill="{TEXT}" letter-spacing="-3">Nikhil Tomar</text>
  <text x="64" y="226" font-family="{SANS}" font-size="22" fill="{MUTED}" letter-spacing="-.2">Full-stack engineer shipping <tspan fill="url(#acc)" font-weight="600">AI-powered products</tspan></text>
  <text x="64" y="256" font-family="{SANS}" font-size="22" fill="{MUTED}" letter-spacing="-.2">for developers, recruiters and creators.</text>
  <text x="64" y="300" font-family="{MONO}" font-size="13" fill="{DIM}">TypeScript · Next.js · Node · Python · Kotlin · LLM agents</text>

  <!-- terminal -->
  <g>
    <rect x="760" y="58" width="376" height="252" rx="14" fill="{CARD}" fill-opacity=".85" stroke="#ffffff" stroke-opacity=".08"/>
    <circle cx="782" cy="80" r="5" fill="#3f3f46"/><circle cx="800" cy="80" r="5" fill="#3f3f46"/><circle cx="818" cy="80" r="5" fill="#3f3f46"/>
    <text x="1114" y="84" text-anchor="end" font-family="{MONO}" font-size="11" fill="{DIM}">~/nikhil</text>
    <line x1="760" y1="98" x2="1136" y2="98" stroke="#ffffff" stroke-opacity=".06"/>
    {tl}
    <rect x="790" y="{cursor_y - 13}" width="8" height="16" fill="{A1}">
      <animate attributeName="opacity" values="1;1;0;0" dur="1s" repeatCount="indefinite"/>
    </rect>
  </g>

  <line x1="64" y1="336" x2="1136" y2="336" stroke="url(#acc)" stroke-opacity=".35"/>
  {mx}"""
    return frame(w, h, body)


def stats(d):
    w, h = 1200, 350
    ys = d["per_year"]
    top = max(ys.values()) or 1
    n = len(ys)
    bw, gap, base, hmax = 64, 26, 292, 118
    x0 = 64
    bars = ""
    for i, (y, c) in enumerate(ys.items()):
        bh = max(4, c / top * hmax)
        x = x0 + i * (bw + gap)
        fill = "url(#accV)" if i == n - 1 else "#27272a"
        delay = 0.15 * i
        bars += f"""
    <rect x="{x}" y="{base}" width="{bw}" height="0" rx="6" fill="{fill}">
      <animate attributeName="height" from="0" to="{bh:.1f}" begin="{delay}s" dur=".9s" fill="freeze" calcMode="spline" keySplines=".2 .8 .2 1"/>
      <animate attributeName="y" from="{base}" to="{base-bh:.1f}" begin="{delay}s" dur=".9s" fill="freeze" calcMode="spline" keySplines=".2 .8 .2 1"/>
    </rect>
    <text x="{x+bw/2}" y="{base-bh-10:.1f}" text-anchor="middle" font-family="{SANS}" font-size="13" font-weight="600" fill="{TEXT if i == n-1 else MUTED}" opacity="0">{fmt(c)}
      <animate attributeName="opacity" from="0" to="1" begin="{delay+.7}s" dur=".3s" fill="freeze"/></text>
    <text x="{x+bw/2}" y="{base+22}" text-anchor="middle" font-family="{MONO}" font-size="12" fill="{DIM}">{y}</text>"""
    # languages
    lx, lw = 690, 446
    seg, cx = "", lx
    for name, pct, col in d["langs"]:
        sw = lw * pct / 100
        seg += f'<rect x="{cx:.1f}" y="112" width="{max(sw,2):.1f}" height="12" fill="{col}"/>'
        cx += sw
    legend = ""
    for i, (name, pct, col) in enumerate(d["langs"]):
        lxp = lx + (i % 2) * 230
        lyp = 162 + (i // 2) * 36
        legend += f"""<circle cx="{lxp+6}" cy="{lyp-4}" r="5" fill="{col}"/>
    <text x="{lxp+20}" y="{lyp}" font-family="{SANS}" font-size="14" fill="{TEXT}">{escape(name)}</text>
    <text x="{lxp+200}" y="{lyp}" text-anchor="end" font-family="{MONO}" font-size="13" fill="{DIM}">{pct:.1f}%</text>"""
    body = f"""
  <defs><linearGradient id="accV" x1="0" y1="1" x2="0" y2="0"><stop offset="0" stop-color="{A1}"/><stop offset="1" stop-color="{A2}"/></linearGradient>
  <clipPath id="lang"><rect x="{lx}" y="112" width="{lw}" height="12" rx="6"/></clipPath></defs>
  <text x="64" y="64" font-family="{SANS}" font-size="13" font-weight="600" fill="{DIM}" letter-spacing="1.6">CONTRIBUTIONS BY YEAR</text>
  <text x="64" y="94" font-family="{SANS}" font-size="15" fill="{MUTED}">Public + private · <tspan fill="{TEXT}" font-weight="600">{d['active_days']}</tspan> active days this year · current streak <tspan fill="{TEXT}" font-weight="600">{d['streak']}d</tspan></text>
  {bars}
  <line x1="640" y1="48" x2="640" y2="310" stroke="#ffffff" stroke-opacity=".06"/>
  <text x="{lx}" y="64" font-family="{SANS}" font-size="13" font-weight="600" fill="{DIM}" letter-spacing="1.6">LANGUAGES · ALL REPOS</text>
  <text x="{lx}" y="94" font-family="{SANS}" font-size="15" fill="{MUTED}">By code size across {d['repos']} repositories</text>
  <g clip-path="url(#lang)">{seg}</g>
  {legend}"""
    return frame(w, h, body, glow=False)


PROJECTS = [
    ("hiring", "DevsUnite Hiring", "AI recruiting agents",
     ["Describe a role in one line — agents source", "candidates, check them against the brief,", "and run outreach, screening and interviews."],
     ["TypeScript", "Postgres", "LLM agents"], "PRIVATE · IN DEVELOPMENT"),
    ("platform", "DevsUnite", "Developer community platform",
     ["Jobs, mentorship and learning roadmaps", "for developers — plus the dashboards and", "APIs that run the whole ecosystem."],
     ["Next.js", "TypeScript", "Node.js"], "PRIVATE · LIVE"),
    ("fitvoice", "FitVoice", "Voice-first AI fitness tracker",
     ["Talk to log workouts and meals; LLMs turn", "speech into structured data. Health Connect", "steps, all stored on-device."],
     ["Android", "TypeScript", "OpenRouter"], "PRIVATE · BETA"),
    ("jobsniper", "JobSniper", "Job-intelligence engine",
     ["Scrapes, dedupes and ranks openings across", "job boards so the right roles surface first.", "Dockerised and schedule-driven."],
     ["Python", "Docker", "Scraping"], "PRIVATE · ACTIVE"),
]


def project(p):
    key, title, sub, lines, tags, status = p
    w, h = 590, 250
    tag_svg, tx = "", 32
    for t in tags:
        tw = 16 + len(t) * 7.4
        tag_svg += f"""<rect x="{tx}" y="196" width="{tw:.0f}" height="26" rx="13" fill="#ffffff" fill-opacity=".05" stroke="#ffffff" stroke-opacity=".08"/>
    <text x="{tx + tw/2:.0f}" y="213" text-anchor="middle" font-family="{MONO}" font-size="12" fill="{MUTED}">{escape(t)}</text>"""
        tx += tw + 8
    desc = "".join(
        f'<text x="32" y="{124 + i*24}" font-family="{SANS}" font-size="15" fill="{MUTED}">{escape(l)}</text>'
        for i, l in enumerate(lines)
    )
    body = f"""
  <rect x="32" y="34" width="4" height="40" rx="2" fill="url(#acc)"/>
  <text x="50" y="54" font-family="{SANS}" font-size="24" font-weight="700" fill="{TEXT}" letter-spacing="-.6">{escape(title)}</text>
  <text x="50" y="76" font-family="{SANS}" font-size="14" fill="url(#acc)" font-weight="500">{escape(sub)}</text>
  <text x="558" y="50" text-anchor="end" font-family="{MONO}" font-size="10.5" fill="{DIM}" letter-spacing="1.2">{status}</text>
  {desc}
  {tag_svg}"""
    return frame(w, h, body, strength=0.45)


def footer():
    w, h = 1200, 120
    body = f"""
  <text x="600" y="58" text-anchor="middle" font-family="{SANS}" font-size="20" font-weight="600" fill="{TEXT}" letter-spacing="-.3">Let's build something <tspan fill="url(#acc)">worth shipping.</tspan></text>
  <text x="600" y="86" text-anchor="middle" font-family="{MONO}" font-size="12" fill="{DIM}">updated {dt.date.today():%b %d, %Y} · generated from live GitHub data</text>"""
    return frame(w, h, body)


LINKS = [
    ("linkedin", "LinkedIn", "in/nikhil-tomar"),
    ("email", "Email", "nikhiltomar2690@gmail"),
    ("resume", "Résumé", "view experience"),
]


def button(key, label, hint):
    w, h = 220, 56
    body = f"""
  <circle cx="26" cy="28" r="4" fill="url(#acc)"/>
  <text x="42" y="25" font-family="{SANS}" font-size="15" font-weight="600" fill="{TEXT}">{escape(label)}</text>
  <text x="42" y="42" font-family="{MONO}" font-size="10.5" fill="{DIM}">{escape(hint)}</text>
  <text x="196" y="34" text-anchor="end" font-family="{SANS}" font-size="16" fill="{A1}">↗</text>"""
    return frame(w, h, body, glow=False).replace('rx="20"', 'rx="14"').replace('rx="19.5"', 'rx="13.5"')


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
  <text x="28" y="92" font-family="{MONO}" font-size="11" fill="{DIM}">{escape(stack)}</text>
  <text x="560" y="46" text-anchor="end" font-family="{SANS}" font-size="18" fill="{A1}">↗</text>"""
    return frame(w, h, body, glow=False)


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    d = fetch()
    (OUT / "hero.svg").write_text(hero(d))
    (OUT / "stats.svg").write_text(stats(d))
    for p in PROJECTS:
        (OUT / f"project-{p[0]}.svg").write_text(project(p))
    (OUT / "footer.svg").write_text(footer())
    for k, l, hint in LINKS:
        (OUT / f"btn-{k}.svg").write_text(button(k, l, hint))
    for k, n, de, st in OSS:
        (OUT / f"oss-{k}.svg").write_text(oss(k, n, de, st))
    print(json.dumps({k: v for k, v in d.items() if k != "langs"}), d["langs"])


if __name__ == "__main__":
    main()
