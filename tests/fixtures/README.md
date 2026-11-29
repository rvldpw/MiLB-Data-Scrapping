# Source fixtures

Captured on 2026-09-13 from the public MLB Stats API:

- `game_750975.json`: first game from `https://statsapi.mlb.com/api/v1/schedule?sportId=12&date=2024-08-01&gameType=R&hydrate=team,linescore`, with `sport_id=12` added as scanner metadata.
- `boxscore_750975.json`: `https://statsapi.mlb.com/api/v1/game/750975/boxscore`.

Game 750975 is Akron at Harrisburg, originally dated 2024-08-01 and resumed 2024-08-02. The fixture exercises actual game statistics versus season totals, bench players, and resumed-game metadata. Source copyright fields are retained.

Captured on 2026-11-29 for the pitch table:

- `game_815486.json` and `feed_815486.json`: a Triple-A game (sport 11, 2026-08-15) from the same schedule request with `sportId=11`, and the first six plays of `https://statsapi.mlb.com/api/v1.1/game/815486/feed/live?fields=...` (the field list in `scanner/fetch.py`). Full tracking: speed, location, spin, break, release, exit speed.
- `game_818921.json` and `feed_818921.json`: the same for a Double-A game (sport 12, 2026-08-15). No pitch tracking: calls, results, trajectory and hit location only.
