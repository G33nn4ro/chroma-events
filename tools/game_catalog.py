#!/usr/bin/env python3
"""Builds game-catalog.json, the games GameChroma plays with, from IGDB and Twitch.

GameChroma reads this file instead of calling IGDB, so the app carries no Twitch secret
and IGDB's limit of four requests per second only applies here, once a day.

usage: python3 tools/game_catalog.py <output> [--specials game.json] [--credentials TwitchCredentials.plist]

The Twitch Client ID and Client Secret come from the TWITCH_CLIENT_ID and TWITCH_CLIENT_SECRET
environment variables (the repository's Actions secrets), or from a property list with the keys
ClientID and ClientSecret. Nothing is written if a source comes back too small, so a bad day
at IGDB never replaces a good catalog.
"""
import datetime
import json
import os
import plistlib
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

FIELDS = "fields name, cover.image_id, first_release_date, themes, platforms, genres, total_rating, total_rating_count;"
# Main games, remakes, remasters and standalone expansions, without editions or DLC.
MAIN = "cover != null & version_parent = null & game_type = (0,4,8,9,10)"
MIN_RATINGS = 5  # Fewer ratings than this and almost nobody would recognize the cover.
EROTIC_THEME = 42
TRENDING_PAGES = 5  # Twitch's top 500 categories.
PAGE = 500  # IGDB's largest page.
MIN_GAMES, MIN_TRENDING = 5000, 50


def credentials(arguments):
    if "--credentials" in arguments:
        with open(arguments[arguments.index("--credentials") + 1], "rb") as file:
            values = plistlib.load(file)
        return values["ClientID"].strip(), values["ClientSecret"].strip()
    client_id, secret = os.environ.get("TWITCH_CLIENT_ID", "").strip(), os.environ.get("TWITCH_CLIENT_SECRET", "").strip()
    if not client_id or not secret:
        sys.exit("Set TWITCH_CLIENT_ID and TWITCH_CLIENT_SECRET, or pass --credentials <plist>.")
    return client_id, secret


class Twitch:
    def __init__(self, client_id, secret):
        self.client_id = client_id
        body = urllib.parse.urlencode({"client_id": client_id, "client_secret": secret,
                                       "grant_type": "client_credentials"}).encode()
        response = self.send(urllib.request.Request("https://id.twitch.tv/oauth2/token", data=body))
        self.token = response["access_token"]

    def send(self, request):
        for attempt in range(5):
            time.sleep(0.3)  # IGDB accepts four requests per second.
            try:
                with urllib.request.urlopen(request, timeout=30) as response:
                    return json.load(response)
            except urllib.error.HTTPError as error:
                if error.code != 429 or attempt == 4:
                    sys.exit(f"{request.full_url} failed: HTTP {error.code}")
                time.sleep(1 + attempt)

    def authorized(self, url, data=None):
        headers = {"Client-ID": self.client_id, "Authorization": "Bearer " + self.token}
        return self.send(urllib.request.Request(url, data=data, headers=headers))

    def igdb(self, query):
        return self.authorized("https://api.igdb.com/v4/games", data=query.encode())

    def top_games(self):
        """IGDB IDs of Twitch's most watched categories, in Twitch's order; Just Chatting and the like have none."""
        ids, cursor = [], None
        for _ in range(TRENDING_PAGES):
            query = {"first": "100"} | ({"after": cursor} if cursor else {})
            response = self.authorized("https://api.twitch.tv/helix/games/top?" + urllib.parse.urlencode(query))
            ids += [int(entry["igdb_id"]) for entry in response["data"] if entry.get("igdb_id", "").isdigit()]
            cursor = (response.get("pagination") or {}).get("cursor")
            if not cursor:
                break
        return list(dict.fromkeys(ids))

    def details(self, ids):
        found = {}
        for start in range(0, len(ids), PAGE):
            chunk = ids[start:start + PAGE]
            for game in self.igdb(f"{FIELDS} where id = ({','.join(map(str, chunk))}) & cover != null; limit {len(chunk)};"):
                found[game["id"]] = game
        return found


def record(game, extra):
    """One game as the app reads it; None for one without a name or a cover, or with erotic content."""
    cover = (game.get("cover") or {}).get("image_id")
    name = (game.get("name") or "").strip()
    if not cover or not name or EROTIC_THEME in game.get("themes", []):
        return None
    entry = {"id": game["id"], "name": name, "cover": cover}
    if "first_release_date" in game:
        entry["released"] = game["first_release_date"]
    entry["ratings"] = game.get("total_rating_count", 0)
    if "total_rating" in game:
        entry["rating"] = round(game["total_rating"], 1)
    entry["platforms"] = sorted(game.get("platforms", []))
    entry["genres"] = sorted(game.get("genres", []))
    if extra:
        entry["extra"] = True
    return entry


def main():
    arguments = sys.argv[1:]
    if not arguments or arguments[0].startswith("--"):
        sys.exit(__doc__)
    output = arguments[0]
    twitch = Twitch(*credentials(arguments))

    games = {}
    offset = 0
    while True:
        page = twitch.igdb(f"{FIELDS} where {MAIN} & total_rating_count >= {MIN_RATINGS}; "
                           f"sort total_rating_count desc; limit {PAGE}; offset {offset};")
        for game in page:
            if entry := record(game, extra=False):
                games[entry["id"]] = entry
        if len(page) < PAGE:
            break
        offset += PAGE
    print(f"{len(games)} games with {MIN_RATINGS}+ ratings")

    trending = twitch.top_games()
    special_ids = []
    if "--specials" in arguments:
        with open(arguments[arguments.index("--specials") + 1]) as file:
            special_ids = [int(item) for event in json.load(file).get("events", [])
                           for item in event.get("items", []) if str(item).isdigit()]
    # Trending games and specials can be editions or barely rated: they come in as extras,
    # which only their own lists show.
    missing = [game_id for game_id in dict.fromkeys(trending + special_ids) if game_id not in games]
    for game in twitch.details(missing).values():
        if entry := record(game, extra=True):
            games[entry["id"]] = entry
    trending = [game_id for game_id in trending if game_id in games]
    print(f"{len(trending)} trending games, {len(missing)} looked up as extras")

    if len(games) < MIN_GAMES or len(trending) < MIN_TRENDING:
        sys.exit(f"Too few games ({len(games)}) or trending games ({len(trending)}): keeping the old catalog.")

    # One game per line, the most rated first, so a day's changes read well in a diff.
    ordered = sorted(games.values(), key=lambda entry: (-entry["ratings"], entry["id"]))
    generated = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    lines = [json.dumps(entry, ensure_ascii=False, separators=(",", ":")) for entry in ordered]
    text = ('{"version":1,"generated":"' + generated + '",\n"trending":' + json.dumps(trending, separators=(",", ":"))
            + ',\n"games":[\n' + ",\n".join(lines) + "\n]}\n")
    json.loads(text)  # Never publish a file the app can't read.
    with open(output, "w", encoding="utf-8") as file:
        file.write(text)
    print(f"Wrote {output}: {len(ordered)} games, {len(text.encode()) // 1024} KB")


if __name__ == "__main__":
    main()
