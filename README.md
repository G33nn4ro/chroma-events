# Chroma specials

The time-limited specials of the Chroma games (CineChroma, GameChroma, MusicChroma, BookChroma), served by GitHub Pages. Each game downloads its own file at launch and shows a special only between its start and end:

| Game | File |
| --- | --- |
| CineChroma | `cine.json` |
| GameChroma | `game.json` |
| MusicChroma | `music.json` |
| BookChroma | `book.json` |

Adding or changing a special is a commit here; the apps don't need an update. Everything in this repository is public, upcoming specials included, so publish each one a few days before it starts rather than months ahead.

## Format (version 1)

```json
{
  "version": 1,
  "events": [
    {
      "id": "marvel-2026",
      "start": "2026-12-15T00:00:00Z",
      "end": "2027-01-01T00:00:00Z",
      "title": { "en": "Marvel", "it": "Marvel" },
      "subtitle": {
        "en": "Every MCU film, ahead of Avengers: Doomsday.",
        "it": "Tutti i film dell'MCU, in attesa di Avengers: Doomsday."
      },
      "rules": { "mode": "Challenge", "clue": "Mosaic", "difficulty": "normal" },
      "leaderboard": "com.GenLig.CineChroma.special.marvel-2026",
      "items": ["movie:299534", "movie:1726", "movie:24428"]
    }
  ]
}
```

- `id`: unique and permanent; scores and leaderboards refer to it.
- `start`, `end`: ISO 8601 in UTC. The special shows from `start` until just before `end`.
- `title`, `subtitle`: by language, among `en`, `it`, `es`, `fr`, `de` and `pt-BR`. A missing language falls back to `en`, which every special needs.
- `rules`: the settings everyone plays with, as the apps name them: `mode` is `Endless` or `Challenge`, `clue` is `Palette` or `Mosaic`, `difficulty` is `easy`, `normal`, `hard` or `extreme`.
- `leaderboard`: optional, for a Challenge only. The Game Center leaderboard's ID, which has to exist and be approved in App Store Connect before the special starts.
- `items`: the titles of the special, at least 8 so every round has four different answers:
  - CineChroma: `movie:<TMDB ID>` or `tv:<TMDB ID>`
  - GameChroma: the IGDB game ID
  - MusicChroma: the Apple Music album ID
  - BookChroma: the Apple Books ID
- `testOnly`: optional; `true` shows the special only in builds run from Xcode, to try it before players see it.

Check that a file is still valid JSON before pushing it, for example with `python3 -m json.tool cine.json`: an app that can't read its file shows no special.

## GameChroma's catalog

`game-catalog.json` holds every game GameChroma can show, so the app calls neither IGDB nor Twitch and carries no secret. The Action in `.github/workflows/game-catalog.yml` rebuilds it with `tools/game_catalog.py` every day at 04:23 UTC, whenever `game.json` or the script changes, and on demand (Actions → Game catalog → Run workflow). It commits the file only when it changed, then asks GitHub Pages to publish it.

It needs two repository secrets (Settings → Secrets and variables → Actions): `TWITCH_CLIENT_ID` and `TWITCH_CLIENT_SECRET`, from the Twitch application's page at [dev.twitch.tv/console/apps](https://dev.twitch.tv/console/apps).

The file (version 1) has:

- `trending`: IGDB IDs of Twitch's most watched games, in Twitch's order.
- `games`: one game per line, the most rated first: `id` (IGDB), `name`, `cover` (IGDB image ID), `released` (Unix time), `ratings` (IGDB's total rating count), `rating` (0–100), `platforms` and `genres` (IGDB IDs). `extra: true` marks a game in only for trending or a special, such as an edition or a game with fewer than 5 ratings.

The script never writes a file with fewer than 5,000 games or 50 trending ones, so a bad day at IGDB leaves yesterday's catalog in place. To run it by hand: `python3 -I tools/game_catalog.py game-catalog.json --specials game.json --credentials <TwitchCredentials.plist>`.

A special's games come into the catalog with the next run, which the push of `game.json` starts: check the Action finished before the special begins.

GitHub turns off scheduled Actions in a public repository after 60 days without activity. If the daily run ever stops, Actions → Game catalog → Enable workflow turns it back on.

## Privacy policy

`privacy.html` is the privacy policy of every Chroma game, linked from their App Store pages: https://g33nn4ro.github.io/chroma-events/privacy.html
