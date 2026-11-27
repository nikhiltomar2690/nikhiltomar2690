#!/usr/bin/env python3
"""Refresh the live-stats block in README.md (between the STATS markers).

Counts public + private work via the GitHub GraphQL API, using GH_TOKEN
(`repo` + `read:user`). Everything outside the markers is left untouched.
"""
import collections
import datetime as dt
import json
import os
import pathlib
import re
import urllib.request

README = pathlib.Path(__file__).resolve().parent.parent / "README.md"
TOKEN = os.environ["GH_TOKEN"]
BAR = 25


def gql(query):
    req = urllib.request.Request(
        "https://api.github.com/graphql",
        data=json.dumps({"query": query}).encode(),
        headers={"Authorization": f"bearer {TOKEN}", "User-Agent": "profile-readme"},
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
        "weeks{contributionDays{contributionCount weekday}}}} " + parts + "}}"
    )
    per_year = {y: v[f"y{y}"]["contributionCalendar"]["totalContributions"] for y in years}
    langs = collections.Counter()
    for n in v["repositories"]["nodes"]:
        if not n["isFork"]:
            for e in n["languages"]["edges"]:
                langs[e["node"]["name"]] += e["size"]
    days = [d for w in v["cal"]["contributionCalendar"]["weeks"] for d in w["contributionDays"]]
    counts = [d["contributionCount"] for d in days]
    streak = 0
    for c in reversed(counts[:-1] if counts and counts[-1] == 0 else counts):
        if not c:
            break
        streak += 1
    weekday = collections.Counter()
    for d in days:
        weekday[d["weekday"]] += d["contributionCount"]
    return {
        "per_year": per_year,
        "lifetime": sum(per_year.values()),
        "last_year": v["cal"]["contributionCalendar"]["totalContributions"],
        "repos": v["repositories"]["totalCount"],
        "prs": v["pullRequests"]["totalCount"],
        "active": sum(1 for c in counts if c),
        "streak": streak,
        "langs": langs,
        "weekday": weekday,
    }


def bar(frac):
    filled = round(frac * BAR)
    return "█" * filled + "░" * (BAR - filled)


def block(d):
    total_langs = sum(d["langs"].values()) or 1
    lt = d["lifetime"] or 1
    years = "\n".join(
        f"{y}        {c:>6,} contributions   {bar(c / lt)}   {c * 100 / lt:05.2f} %"
        for y, c in d["per_year"].items()
    )
    langs = "\n".join(
        f"{k:<15} {bar(s / total_langs)}   {s * 100 / total_langs:05.2f} %"
        for k, s in d["langs"].most_common(6)
    )
    names = ["Sunday", "Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday"]
    wk_total = sum(d["weekday"].values()) or 1
    best = names[max(d["weekday"], key=d["weekday"].get)]
    week = "\n".join(
        f"{names[i]:<15} {d['weekday'][i]:>5,} contributions   {bar(d['weekday'][i] / wk_total)}   {d['weekday'][i] * 100 / wk_total:05.2f} %"
        for i in [1, 2, 3, 4, 5, 6, 0]
    )
    today = dt.date.today().strftime("%d %b %Y")
    return f"""<!--START_SECTION:stats-->
<p align="center">────୨ৎ──── <b>{d['lifetime']:,}</b> contributions · <b>{d['prs']:,}</b> pull requests · <b>{d['repos']}</b> repos ────୨ৎ────</p>

📈 **Every year, more cursed energy** <sub>(public + private)</sub>

```text
{years}
```

🗓️ **Most productive on {best}** · {d['active']} active days this year · {d['streak']}-day streak

```text
{week}
```

💬 **Languages across all repos**

```text
{langs}
```

<sub>✧ auto-updated {today} from live GitHub data ✧</sub>
<!--END_SECTION:stats-->"""


def main():
    text = README.read_text()
    new = re.sub(r"<!--START_SECTION:stats-->.*?<!--END_SECTION:stats-->", lambda _: block(fetch()), text, flags=re.S)
    README.write_text(new)


if __name__ == "__main__":
    main()
