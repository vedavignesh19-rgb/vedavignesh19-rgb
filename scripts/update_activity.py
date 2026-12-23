"""Render a public GitHub contribution dashboard. Uses GitHub's GraphQL API."""
import datetime as dt
import html
import json
import os
import pathlib
import urllib.request

QUERY = """
query($login: String!) {
  user(login: $login) {
    contributionsCollection {
      contributionCalendar {
        totalContributions
        weeks { contributionDays { date contributionCount contributionLevel } }
      }
    }
    repositories(first: 1, privacy: PUBLIC, ownerAffiliations: OWNER) { totalCount }
  }
}
"""
def fetch():
    request = urllib.request.Request(
        "https://api.github.com/graphql",
        data=json.dumps({"query": QUERY, "variables": {"login": "vedavignesh19-rgb"}}).encode(),
        headers={"Authorization": "Bearer " + os.environ["GITHUB_TOKEN"],
                 "Content-Type": "application/json", "User-Agent": "vedha-profile-dashboard"},
        method="POST",
    )
    with urllib.request.urlopen(request, timeout=30) as response:
        result = json.load(response)
    if result.get("errors") or not result.get("data", {}).get("user"):
        raise RuntimeError("GitHub did not return contribution calendar data")
    return result["data"]["user"]

def render(user):
    cal = user["contributionsCollection"]["contributionCalendar"]
    weeks = cal["weeks"]
    days = sorted((day for week in weeks for day in week["contributionDays"]), key=lambda d: d["date"])
    if not days or not 50 <= len(weeks) <= 54:
        raise ValueError("Unexpected contribution calendar")
    counts = [d["contributionCount"] for d in days]
    longest = run = 0
    for count in counts:
        run = run + 1 if count else 0
        longest = max(longest, run)
    current = 0
    # Today may still be in progress; count yesterday's ongoing streak too.
    for count in reversed(counts if counts[-1] else counts[:-1]):
        if count == 0:
            break
        current += 1
    updated = dt.datetime.now(dt.timezone.utc).strftime("%d %b %Y")
    values = [str(cal["totalContributions"]), f"{current}d", f"{longest}d", str(user["repositories"]["totalCount"])]
    labels = ["Contributions", "Current streak", "Longest streak", "Public repositories"]
    palette = ["#e3eaf2", "#c6edf2", "#73d7df", "#25a2bd", "#245d82"]
    rank = dict(zip(["NONE","FIRST_QUARTILE","SECOND_QUARTILE","THIRD_QUARTILE","FOURTH_QUARTILE"], range(5)))
    def text(x,y,label,size=12,color="#52647a",extra=""):
        return f'<text x="{x}" y="{y}" font-size="{size}" fill="{color}" {extra}>{html.escape(str(label))}</text>'
    def rect(x,y,w,h,fill,rx=2.3,stroke="none"):
        return f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{rx}" fill="{fill}" stroke="{stroke}"/>'
    nodes = ['<svg xmlns="http://www.w3.org/2000/svg" width="1000" height="300" viewBox="0 0 1000 300" role="img">',
             f'<title>GitHub activity as of {updated}</title>',rect(1,1,998,298,"#f1f6fc",17,"#d4e0ec"),
             '<g font-family="Segoe UI,Arial,sans-serif">',text(22,30,"GITHUB ACTIVITY",14,"#19324b",'font-weight="700" letter-spacing="1.4"'),
             text(978,29,"Last 12 months",12,"#60758a",'text-anchor="end"')]
    for i,(value,label) in enumerate(zip(values,labels)):
        x=22+i*240
        nodes += [rect(x,48,226,65,"#ffffff",8,"#dbe4ef"), text(x+14,77,value,24,"#172d45",'font-weight="700"'), text(x+14,98,label)]
    step=880/len(weeks)
    seen_months=set()
    last_label=-99
    for col,week in enumerate(weeks):
        x=84+col*step
        for day in week["contributionDays"]:
            date=dt.date.fromisoformat(day["date"])
            row=(date.weekday()+1)%7
            key=(date.year,date.month)
            if key not in seen_months:
                seen_months.add(key)
                if col-last_label>=2:
                    nodes.append(text(round(x,2),130,date.strftime("%b"),11,"#6b8095"))
                    last_label=col
            nodes.append(rect(round(x,2),round(138+row*16.7,2),round(step*.8,2),13.4,palette[rank[day["contributionLevel"]]]))
    for label,row in [("Mon",1),("Wed",3),("Fri",5)]:
        nodes.append(text(22,148+16.7*row,label,12,"#64748b"))
    nodes.append(text(22,275,"Source: GitHub contribution calendar · updated "+updated,11,"#64748b"))
    nodes.append(text(823,275,"Less",11,"#64748b"))
    for i,color in enumerate(palette):
        nodes.append(rect(852+i*15,264,12,12,color,2))
    nodes += [text(978,275,"More",11,"#64748b",'text-anchor="end"'),"</g></svg>"]
    return "\n".join(nodes)+"\n"

if __name__ == "__main__":
    svg=render(fetch())
    path=pathlib.Path("assets/activity.svg")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(svg,encoding="utf-8")
