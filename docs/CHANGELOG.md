# Changelog

## 2.3 — Dashboard: player cards and a simpler layout

- Players are cards (photo, team, the big number, a season trend line, three measures with rank bars) on Overview, the team roster and the similar-players list. A card opens that player's page.
- Overview opens on a Players tab with a name search across everyone and a "Rank by" strip; the full table sits in an expander. Charts moved to their own tab.
- Player page: a header card (photo, club, today's level, bio), rank bars on the headline numbers, and six tabs instead of nine (Games and More gather the smaller ones).
- Pick lists are restyled (white rounded sheet, highlighted row) and player choices read "Name · position · team" instead of an ID. The roster's "Where they are today" filter is a row of chips.
- Phone layout: one card per row, choice strips scroll sideways, no wrapped labels at 375 px.
- `dashboard/requirements.txt` now keeps Streamlit at 1.68 instead of any release below 2. Releases after 1.51 draw pick lists and tabs with different markup; there an open list had no background and showed the page through it. The list is styled for both markups now. (1.51 itself cannot be the pin: it needs pyarrow below 22, which has no build for Python 3.14.)
- Select boxes, tabs, chosen segments and multi-pick tags are styled for the newer Streamlit markup as well, so 1.68 looks like 1.51 did.
- Fixed on newer Streamlit: after another level was picked, the League box kept showing the old league's name (the data was already the new league's).
- Fixed: opening a player from another page reset the sidebar filters to their defaults. Sidebar choices now carry across pages; a choice a list no longer offers falls back to the default.
- Fixed: a direct link to a page (for example `/Player_Dashboard`) showed `KeyError: '_context'` when it was the first visit after a restart. The page files moved from `dashboard/pages/` to `dashboard/views/`: Streamlit treats a folder named `pages` as its older multipage layout and ran the file without `Home.py`. Links are unchanged.

## 2.2 — Pitch by pitch, fielding, scouting tab

- Added the `pitches` table: one row per pitch from the game feed, with speed, location, spin, break, release point, exit speed, launch angle, hit location, the count, the base state, the score and the plate-appearance result. Tracking columns are null where the park has none (see the README).
- Added the `fielding` table, and `lineup_order` and `positions_played` on batting rows.
- Turning the pitch table on reopens stored seasons once and fetches each game again (`PITCHES=0` leaves it out). Games stored earlier are marked by a `pitches` count in `state/SEASON.json`.
- The feed request asks for only the fields the table reads, about half the data.
- Dashboard design: an iOS-style look across every page (system font, large titles, rounded cards, frosted top bar, pill tabs and controls, blue and orange), one chart style with hairline grids and rounded bars, activity rings for shares, and a colour-scaled scatter with a measure explorer on Overview.
- Dashboard: a Growth tab on the player page: the last 5, 10 or 20 games against the games before (or the whole view) with each move marked better or worse, season by season in the selected data, and a career by season and level from the MLB Stats API with changes from the row above and a chart.
- Dashboard: pitcher Pitch lab and hitter Batted balls and approach views (see the dashboard README). New measures: barrel rate, average launch angle, contact and zone-swing rates, first-pitch strikes, put-away rate, vertical approach angle, attack zones, release angle, spin tilt, and results by count.
- Dashboard: Field and Arm grades for hitters from the fielding table, ranked against players at the same position (see the dashboard README for what each measures).
- Dashboard: a Scouting tab on the player page with 20-80 tool grades against peers, strengths and weaknesses, role, risk flags, first- against second-half and situation results, pitcher arsenal, speed by game, location, movement and release maps, hitter contact quality, spray chart, zone map, splits by pitcher hand and pitch type, game-by-game tables, every pitch of a game, a live roster-moves lookup and a downloadable scouting report with spaces for makeup and the recommendation.

## 2.1 — Triple-A, postseason and off-season leagues

- Added Triple-A (sport ID 11) and postseason games; `game_type` separates them from the regular season.
- Added the off-season leagues (sport ID 17, `team_level` `WIN`): Arizona Fall League, the Caribbean and Australian winter leagues, the Caribbean Series.
- A year now stays open until its last game instead of closing on 1 January, because those leagues play into February.
- Added All-Star and exhibition games (`game_type` `A` and `E`); with them every game the source lists for these levels is collected.
- An existing dataset is extended in place: a wider scope reopens stored seasons and fetches only the new games.
- Fixed: a postponed game stayed excluded forever, so its make-up was never collected. Exclusions now end when the schedule entry changes.
- Fixed: `python -m pytest` failed on a leftover test of the old Google Sheets pipeline. Removed it with the two unused modules it needed; added the missing `.gitignore`.
- Dashboard: Triple-A and off-season levels, and a Games filter (Regular, Postseason, Exhibition, All) that shows the kinds a league has.
- Dashboard fixed: sidebar titles and labels were near-white on a white sidebar; the sidebar now has the dark background its text was styled for.
- Dashboard analysis: league spread and monthly trends, club season paths, expected wins and luck, record by situation, playing-time charts, player form, streaks, game scores, out profile and most similar players.
- Dashboard layout: short one-line card titles, compact table headers with the full name on hover, tidy label-value rows on phones, readable page links in the sidebar.

## 2.0 — Hugging Face game logs

- Replaced Google Sheets/Apps Script and the season-summary XLSX pipeline with Parquet game logs on Hugging Face.
- Added league/team partitions, human-readable catalog, and separate batting/pitching viewer configurations.
- Switched to schedule discovery and actual box-score `stats`; preserved extra fields as JSON.
- Added final game scores and all historical participants, removing current-active and MLB-debut exclusions.
- Added daily sequential season backfill from 2021, game checkpoints, current-year refresh, and automatic year rollover.
- Added atomic data/state commits, concurrent-write protection, explicit failures, local preview, and regression tests.
