"""The contribution calendar from GitHub's GraphQL API, as weeks of 7 (Sunday first)."""
import datetime
import json
import urllib.request

QUERY = """query($login:String!){user(login:$login){contributionsCollection{contributionCalendar{
weeks{contributionDays{date contributionCount weekday}}}}}}"""
EPOCH_SUNDAY = datetime.date(1970, 1, 4)


def fetch(login, token):
    req = urllib.request.Request(
        "https://api.github.com/graphql",
        data=json.dumps({"query": QUERY, "variables": {"login": login}}).encode(),
        headers={"Authorization": f"bearer {token}", "Content-Type": "application/json", "User-Agent": "year-world"},
    )
    with urllib.request.urlopen(req, timeout=30) as res:
        body = json.load(res)
    if body.get("errors"):
        raise SystemExit(f"error: GitHub API: {body['errors'][0].get('message')}")
    weeks = body["data"]["user"]["contributionsCollection"]["contributionCalendar"]["weeks"]
    return calendar([(d["date"], d["contributionCount"]) for w in weeks for d in w["contributionDays"]])


def calendar(days):
    """[(iso date, count)] in order -> (counts, (first, last date), absolute week of the first column)."""
    first = datetime.date.fromisoformat(days[0][0])
    sunday = first - datetime.timedelta(days=(first.weekday() + 1) % 7)
    counts = []
    for iso, c in days:
        i = (datetime.date.fromisoformat(iso) - sunday).days
        while len(counts) <= i // 7:
            counts.append([None] * 7)
        counts[i // 7][i % 7] = c
    return counts, (days[0][0], days[-1][0]), (sunday - EPOCH_SUNDAY).days // 7
