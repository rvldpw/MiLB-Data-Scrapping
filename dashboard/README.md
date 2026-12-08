# Farmboard

The look follows iOS: system font, large titles, white rounded cards on a light grey ground, a frosted top bar, pill controls, Apple blue with orange as its opposite, and one chart style throughout.

Streamlit dashboard for MiLB player game logs. It reads the data the scanner produces and adds a season and date filter, a "where is the player today" filter, player and team pages, and a roster what-if page.

## Run locally

Python 3.11 or 3.12. From the repository root:

```sh
python -m pip install -r dashboard/requirements.txt
python -m streamlit run dashboard/Home.py
```

The app starts on the Hugging Face dataset (`rvlpw/milb-game-logs` by default). Under **Data source** in the sidebar you can switch to the five included sample games or to a local folder. A local folder needs `data/season-YYYY/league-ID/team-ID/{batting,pitching}.parquet`, and for the Scouting tab also `pitches/season-YYYY/league-ID/YYYY-MM.parquet`. The Hugging Face dataset also needs the scanner's `catalog.json`.

On Streamlit Community Cloud, use `dashboard/Home.py` as the entrypoint and `dashboard/requirements.txt` for packages. A private dataset needs a read token in secrets:

```toml
HF_TOKEN = "your-read-token"
```

`HF_TOKEN`, `HF_REPO_ID` and `DASHBOARD_SOURCE=hub` also work as environment variables. Keep tokens out of Git.

## Filters

The sidebar filters apply to every page.

- **From / To season.** Pick different seasons to cover several years, for example 2021 to 2023. Rates and peer averages then pool all of them.
- **Level and league.** The off-season leagues (Arizona Fall League, winter leagues, Caribbean Series) are one level, *Off-season*; their season is the year they start in.
- **Games.** Shown when the league has more than regular-season games: Regular (the default), Postseason, Exhibition (All-Star games and exhibitions) or All. Season totals stay regular-season unless you change it; the scope bar, reports and scenarios say when other games are included.
- **Players.** Everyone who played, only those still at this level today, only those who moved up, or any levels you pick.
- **Exact dates.** Narrows the chosen seasons to a start and end date.

## Scouting tab (player page)

Every view compares the player with others at the same level, league and dates, and uses the peer minimum set on the Performance tab.

- **Tool grades** on the 20-80 scale (50 is average, 10 points is one standard deviation): hitters get Hit, Power, Discipline and Speed; pitchers get Stuff, Bat-missing, Command and Run prevention. Speed is steals and triples, a stand-in, because sprint speed is not in the data. Field and Arm come from the `fielding` table and rank him only among players at his main position: Field is errors per 100 chances and chances a game (a stand-in for range, since chances depend on the pitching staff); Arm is runners thrown out for catchers and assists for outfielders, and an infielder gets none, because a box score measures no other arm. A fielding table shows every position he played.
- **Strengths and weaknesses**: the measures in the top or bottom 30% of peers.
- **Role and risk**: starter or reliever profile, positions and lineup spot, and plain-language flags (small sample, a batting average on balls in play far from normal, ERA far from FIP, a fastball-speed drop across outings, no pitch tracking).
- **Approach and competitiveness**: first against second half of the games, and results with runners in scoring position and in close games late. These are stand-ins. Makeup, work habits and learning cannot be read from results: the report has spaces for them.
- **Pitcher: Pitch lab.** Pick a pitch type (or All) and every view follows. Summary tiles: velocity (average, top), spin rate with a clock-face tilt (12:00 is backspin), induced vertical and horizontal break, and release angle, height, side, across and reach. Views: Summary (release, movement and location side by side), Release (over the mound), Movement, Location (dots, count, whiff and exit-speed maps, plus where he attacks: heart, shadow, chase, waste), Velocity (by game and by pitch number), Approach (swing, chase, whiff, called-plus-whiff, first-pitch strikes, put-away rate, pitch mix by count, results by count) and Table (Stuff, Results and Zones, with vertical approach angle per pitch type).
- **Hitter: Batted balls and approach.** Cards for exit speed, top-10% exit speed, max, launch angle, barrel rate, hard-hit and sweet-spot rates. Views: Contact (a polar exit-speed and launch-angle chart coloured by result with the barrel zone shaded, a spray chart on a field, kind of contact and direction against the league), Approach (swing, zone swing, chase, contact, zone contact and whiff rings, by count, by pitch type), Zones (zone maps and attack zones), Splits (lefties and righties, pitch families) and Games.
- **Every game**: a game-by-game table, every pitch of a picked game, and a download of every pitch with all columns.
- **Roster moves**: trades, waivers, signings and selections, looked up live from the MLB Stats API when you press the button.
- **Scouting report**: a markdown download with the grades, strengths, weaknesses, risk flags and your notes.

Pitch tracking exists for Triple-A from 2023 and part of Single-A. Elsewhere the tab shows what the box score and the pitch results give: calls, results, contact type and hit location.

## Growth tab (player page)

- **Recent games**: the last 5, 10 or 20 games against the games before them (or the whole view), on the key measures, each with its signed move: blue is a move for the better, orange for the worse (a lower ERA is better, a lower strikeout rate is better for a hitter). A trend chart follows.
- **Season by season in this data**: each season and level in the selected seasons, with the change from the row above. Pick more than one season in the sidebar to see it.
- **Career by season**: press the button for every level he has played, from the MLB Stats API. It reaches back before this dataset and across levels, with a chart, a level-move marker and the same signed changes. A change is left blank when either season is under 50 PA or 15 IP.

## Where a player is today

Level now comes from the MLB Stats API, not from the game logs. The player's current team is matched to a level: MLB, Triple-A, Double-A, High-A, Single-A, Rookie / complex. "Other league" is independent, foreign or winter ball. "No team" means the API lists no club. It is not treated as a release or retirement. Injured list and similar roster status is shown when the team's roster lists it.

Lookups are cached in `dashboard/cache/` (people for 3 days, teams and rosters for 1 day). The folder is ignored by Git.

## Pages

- **Overview.** Four tabs. *Players*: one card per player (photo, team, level today, the ranked number, a line of the season, three measures with rank bars); search by name, pick the ranking with *Rank by*, and tap a card to open that player's page. The full table is in an expander below. *Charts*: league averages, a scatter of all players and a measure explorer. *League*: how the players spread on one metric, how games go (home wins, one-run games, shutouts) and scoring month by month. *Teams*: one card per club with the path of its season, runs scored against runs allowed, and standings with expected wins and luck. Roster and similar-player lists use the same cards.
- **Player lab.** One player: trend (rolling or season to date), peer percentiles, form over the last ten appearances, hitting and on-base streaks or start quality with game scores, how the outs are made, game log, splits (month, home and away, opponent, wins and losses), comparison, the most similar players, news, full metric sheet and a downloadable report.
- **Team room.** Record with the one its runs suggest, the path of the season, record by situation (home, away, one-run games, by month), offense by position, who gets the at-bats and the innings, roster, starters vs. relievers, results. The roster has the same *Open one of these players* jump.
- **Roster scenarios.** Move players between two teams and compare the totals. It replays recorded stats and predicts nothing.
- **Analyst guide.** A beginner's path into the job: how to read a minor-league player, the level ladder and typical ages, which metrics to learn first, how much data a rate needs before it means anything, mistakes to avoid, the full metric dictionary, data coverage and the rules behind every figure.

## Performance

Rates for every player, split and rolling window are computed for all groups at once rather than one player at a time, so a full league table builds in well under a second. Player level lookups are cached in memory for the session as well as on disk, and MLB Stats API calls retry on rate limits.

## What readers never see

Plumbing columns (the raw source JSON, the fetch URL and timestamp, internal intermediate values) are stripped from every on-screen table. Metrics are shown by their conventional code, never an internal key.

## Data handling

- All 38 batting and 54 pitching fields from the scanner are kept. Values missing from a column are filled from `raw_stats_json` when present. Anything still missing shows as N/A, never zero.
- Rates come from summed counts, not averages of game rates. Innings are counted in outs (5.2 innings is 17 outs).
- Games are counted once per game and team. Players are matched by ID, not name.
- Percentiles need at least five players and use the middle rank for ties.
- wOBA uses fixed weights. Estimated wRC, the OPS index and FIP are estimates without park adjustment, and are labeled that way.
- The position map shows hitting by listed position, not defense.

## Tests

```sh
python -m pip install pytest
python -m pytest dashboard/tests -q
```
