"""Replace each refreshed game's rows in the affected team tables."""
from collections import defaultdict
from io import BytesIO

import pyarrow as pa
import pyarrow.compute as pc
import pyarrow.parquet as pq

from .schema import schema_for

# What makes a row unique in each table; the game comes first.
ROW_KEYS = {"batting": ("game_pk", "team_id", "player_id"), "pitching": ("game_pk", "team_id", "player_id"),
            "fielding": ("game_pk", "team_id", "player_id"), "pitches": ("game_pk", "at_bat_index", "event_index")}


def merge_games(store, batch, game_index):
    replacements, incoming = defaultdict(set), defaultdict(list)
    known_paths = {path for entry in game_index.values() for path in entry.get("paths", [])}
    for result in batch:
        previous = game_index.get(str(result.game_pk), {})
        for path in set(previous.get("paths", [])) | result.tables.keys():
            replacements[path].add(result.game_pk)
        for path, rows in result.tables.items():
            incoming[path].extend(rows)
    files = {}
    for path, game_ids in replacements.items():
        raw = store.read(path)
        if raw is None and path in known_paths:
            raise ValueError(f"Table {path} is missing but progress says it exists; restore it before continuing")
        kind = "pitches" if path.startswith("pitches/") else path.rsplit("/", 1)[-1].removesuffix(".parquet")
        schema, order = schema_for(kind), ROW_KEYS[kind]
        old = pq.read_table(BytesIO(raw)) if raw is not None else schema.empty_table()
        # Arrow throughout: a month of pitches is far too large to round-trip through Python dicts.
        old = old.filter(pc.invert(pc.is_in(old["game_pk"], value_set=pa.array(sorted(game_ids), pa.int64()))))
        # A file written by an older scanner may lack a column added since: it reads as null.
        old = pa.Table.from_arrays([old[f.name].cast(f.type) if f.name in old.column_names else pa.nulls(old.num_rows, f.type)
                                    for f in schema], schema=schema)
        table = pa.concat_tables([old, pa.Table.from_pylist(incoming[path], schema=schema)])
        if table.group_by(list(order)).aggregate([]).num_rows != table.num_rows:
            raise ValueError(f"Duplicate row in {path}")
        table = table.sort_by([("game_date", "ascending"), *[(column, "ascending") for column in order]])
        buffer = BytesIO()
        pq.write_table(table, buffer, compression="zstd")
        files[path] = buffer.getvalue()
    return files


def dataset_card(catalog, pitches=False):
    leagues = sorted({int(row["league_id"]) for row in catalog.values()})
    lines = ["---", "language:", "- en", "tags:", "- baseball", "- milb"]
    if leagues:
        lines.append("configs:")
        if pitches:
            lines += ["- config_name: pitches", "  data_files:", "  - split: train", '    path: "pitches/season-*/league-*/*.parquet"']
        for kind in ("batting", "pitching", "fielding"):
            lines += [f"- config_name: {kind}"]
            if kind == "batting":
                lines.append("  default: true")
            lines += ["  data_files:", "  - split: train", f'    path: "data/season-*/league-*/team-*/{kind}.parquet"']
            for league in leagues:
                lines += [f"- config_name: league-{league}-{kind}", "  data_files:", "  - split: train",
                          f'    path: "data/season-*/league-{league}/team-*/{kind}.parquet"']
    lines += ["---", "", "# MiLB player game logs", "",
              "One row per player, game, team, and statistic group. Regular-season and postseason games at Triple-A, Double-A, High-A, Single-A, and the off-season leagues, subject to configured coverage.",
              "`team_level` `WIN` marks the off-season leagues: the Arizona Fall League, the Caribbean and Australian winter leagues, and the Caribbean Series. Their `season` is the year they start in, so a 2025 season runs from October 2025 into February 2026.",
              "`game_type` is `R` for the regular season, `A` for an All-Star game and `E` for an exhibition; every other value is a postseason round (in the minors `L` and `W` are league playoffs and `C` is the Triple-A title game). Filter on it before computing season totals.",
              "", "Source: [MLB Stats API](https://statsapi.mlb.com). Data is extracted from box-score `stats`, never `seasonStats`.",
              "Missing statistics are null. `pitching_IP_str` uses baseball notation; use `pitching_outs` for arithmetic.",
              "", "Files are grouped by season, historical league ID, and team ID. `catalog.json` maps IDs to names and table paths.",
              "The `train` split is a loading convention; no training/test split has been applied.",
              *(["", "The `pitches` config has one row per pitch (`pitches/season-*/league-*/YYYY-MM.parquet`): pitcher, batter, count, "
                 "pitch type and call, speed, plate location, spin, break, release point, and for balls in play the exit speed, launch angle, "
                 "distance and hit location. Tracking fields are null where a park has none: Double-A and High-A, Triple-A before 2023, and "
                 "part of Single-A."] if pitches else []),
              "", "`state/index.json` records season completion; partially backfilled seasons can be visible.",
              "`state/SEASON.json` records the games successfully stored. Current-season games are refreshed incrementally.",
              "Player coverage includes everyone with a game stat line, including MLB veterans and players no longer active.",
              "", "Historical seasons are frozen after completion. Late corrections outside the configured recent-game window may require an explicit re-fetch.",
              "", "## League names by season", "", "| Season | League ID | League | Level |", "| --- | --- | --- | --- |"]
    names = {(r["season"], r["league_id"], r["league_name"], r["team_level"]) for r in catalog.values()}
    lines += [f"| {season} | {lid} | {name} | {level} |" for season, lid, name, level in sorted(names)]
    return ("\n".join(lines) + "\n").encode()
