"""Fetch Copa del Rey matches for Barcelona / Real Madrid from ESPN's public API.

football-data.org's free tier doesn't cover Copa del Rey, so we pull it from ESPN
(no API key needed) and map the two clubs to their football-data team IDs so the
existing rating rule keeps working.
"""

import datetime

import requests

SCOREBOARD_URL = "https://site.api.espn.com/apis/site/v2/sports/soccer/esp.copa_del_rey/scoreboard"
COMPETITION = "Copa del Rey"

# ESPN team ID -> football-data.org team ID. Only these two clubs are included.
TRACKED_TEAMS = {
    83: 81,  # FC Barcelona -> football-data 81
    86: 86,  # Real Madrid CF -> football-data 86
}

HEADERS = {"User-Agent": "Mozilla/5.0 (soccalendar)"}


def _fetch_day(day: datetime.date) -> list:
    resp = requests.get(
        SCOREBOARD_URL,
        headers=HEADERS,
        params={"dates": day.strftime("%Y%m%d")},
        timeout=20,
    )
    resp.raise_for_status()
    return resp.json().get("events", [])


def fetch_matches(days_ahead: int, days_behind: int = 0) -> list:
    """Barcelona / Real Madrid Copa del Rey matches in the date window."""
    today = datetime.date.today()
    start = today - datetime.timedelta(days=days_behind)
    end = today + datetime.timedelta(days=days_ahead)

    matches = []
    day = start
    while day <= end:
        for event in _fetch_day(day):
            comp = event.get("competitions", [{}])[0]
            home = away = None
            for c in comp.get("competitors", []):
                team = c.get("team", {})
                if c.get("homeAway") == "home":
                    home = (c, team)
                elif c.get("homeAway") == "away":
                    away = (c, team)
            if not home or not away:
                continue
            home_id = TRACKED_TEAMS.get(int(home[1].get("id", 0)))
            away_id = TRACKED_TEAMS.get(int(away[1].get("id", 0)))
            if home_id is None and away_id is None:
                continue

            utc = event.get("date", "")
            if not utc:
                continue
            status_type = comp.get("status", {}).get("type", {})
            finished = status_type.get("state") == "post" or status_type.get("completed", False)

            matches.append({
                "id": f"espn-{event.get('id')}",
                "home_team": home[1].get("displayName", "Unknown"),
                "away_team": away[1].get("displayName", "Unknown"),
                "home_id": home_id if home_id is not None else int(home[1].get("id", 0)),
                "away_id": away_id if away_id is not None else int(away[1].get("id", 0)),
                "start_time": datetime.datetime.fromisoformat(utc.replace("Z", "+00:00")),
                "competition": COMPETITION,
                "status": "FINISHED" if finished else status_type.get("name", ""),
                "score_home": home[0].get("score") if finished else None,
                "score_away": away[0].get("score") if finished else None,
            })
        day += datetime.timedelta(days=1)
    return matches
