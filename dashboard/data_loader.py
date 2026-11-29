"""Load only a selected season/league; preserve source columns and missingness."""
from pathlib import Path
import json
import os
import re
from concurrent.futures import ThreadPoolExecutor

import numpy as np
import pandas as pd
import pyarrow.parquet as pq
import streamlit as st
from huggingface_hub import HfApi, hf_hub_download

from dashboard.metric_catalog import RAW_FIELDS
from dashboard.pitch_metrics import BOX_SCORE_KEYS, LAB_COLUMNS, READ_COLUMNS, additive, combine, rates

ROOT = Path(__file__).resolve().parents[1]
DATASET_ID = os.getenv("HF_REPO_ID", "rvlpw/milb-game-logs")
LEVEL_LABEL = {"A": "Single-A", "A+": "High-A", "AA": "Double-A", "AAA": "Triple-A", "WIN": "Off-season"}
# How `game_type` codes group for readers; any other code is a postseason round.
GAME_KIND = {"R": "Regular", "A": "Exhibition", "E": "Exhibition"}
POSITION_ORDER = ["C", "1B", "2B", "3B", "SS", "OF", "DH", "UT"]
POSITION_GROUP = {p: p for p in POSITION_ORDER} | {"LF": "OF", "CF": "OF", "RF": "OF", "P": "P"}
PATH_PATTERN = re.compile(r"data/season[-=](\d+)/league[-=](\d+)/team[-=](\d+)/(batting|pitching)\.parquet$")


def server_token():
    token = os.getenv("HF_TOKEN")
    if not token:
        try:
            token = st.secrets.get("HF_TOKEN")
        except (FileNotFoundError, st.errors.StreamlitSecretNotFoundError):
            token = None
    return token


def clean_data(df, kind):
    df = df.copy()
    if df.empty:
        return pd.DataFrame(columns=["season", "team_level", "league_id", "league_name", "player_id", "team_id",
                                     "player_full_name", "team_name", "game_pk", "game_date", "game_type", "pos_group", "role",
                                     *RAW_FIELDS[kind].values()])
    aliases = {"team_league_id": "league_id", "team_league": "league_name", "team_level_id": "sport_id"}
    for old, new in aliases.items():
        if new not in df and old in df:
            df[new] = df[old]
    required = ["player_id", "team_id", "game_pk", "season", "game_date", "team_level", "league_id"]
    missing = [c for c in required if c not in df]
    if missing:
        raise ValueError("Missing required dataset columns: " + ", ".join(missing))
    def decode(value):
        try:
            result = json.loads(value) if isinstance(value, str) else {}
            return result if isinstance(result, dict) else {}
        except (TypeError, ValueError):
            return {}
    raw = df.get("raw_stats_json", pd.Series("{}", index=df.index)).map(decode)
    for source, column in RAW_FIELDS[kind].items():
        values = df[column] if column in df else pd.Series(np.nan, index=df.index)
        fallback = raw.map(lambda item: item.get(source, np.nan))
        df[column] = values.where(values.notna(), fallback)
        if column != "pitching_IP_str":
            df[column] = pd.to_numeric(df[column], errors="coerce")
    for col in ("player_id", "team_id", "game_pk", "season", "league_id"):
        df[col] = pd.to_numeric(df[col], errors="coerce").astype("Int64")
    df["game_date"] = pd.to_datetime(df["game_date"], errors="coerce")
    if df[required].isna().any().any():
        raise ValueError("Some rows have invalid game dates or missing identity fields")
    for col, fallback in (("player_full_name", "Unknown player"), ("team_name", "Unknown team"),
                          ("league_name", "Unknown league"), ("player_position", "Unknown")):
        if col not in df:
            df[col] = fallback
        df[col] = df[col].fillna(fallback)
    # Files written before postseason games were collected have no game type: all regular season.
    df["game_type"] = df["game_type"].fillna("R") if "game_type" in df else "R"
    df["month"] = df["game_date"].dt.strftime("%Y-%m")
    df["pos_group"] = df["player_position"].map(POSITION_GROUP).fillna("UT")
    if kind == "pitching":
        def outs(value):
            try:
                a, _, b = str(value).partition(".")
                return int(a) * 3 + int(b or 0) if b in ("", "0", "1", "2") else np.nan
            except ValueError:
                return np.nan
        df["pitching_outs"] = df["pitching_outs"].fillna(df["pitching_IP_str"].map(outs))
        df["role"] = np.where(df["pitching_GS"].isna(), "Unknown", np.where(df["pitching_GS"] > 0, "SP", "RP"))
    keys = ["game_pk", "team_id", "player_id"]
    if "fetched_at" in df:
        df = df.sort_values("fetched_at", na_position="first")
    return df.drop_duplicates(keys, keep="last").sort_values(["game_date", "game_pk", "player_id"]).reset_index(drop=True)


@st.cache_data(ttl=900, show_spinner=False)
def source_catalog(source, location, token=None):
    if source == "Hugging Face":
        info = HfApi(token=token).repo_info(location, repo_type="dataset")
        revision = info.sha
        files = [f.rfilename for f in info.siblings]
        if "catalog.json" not in files:
            raise ValueError("This dataset has no catalog.json yet. Finish the scanner's first checkpoint, then refresh.")
        file = hf_hub_download(location, "catalog.json", repo_type="dataset", revision=revision, token=token)
        entries = json.loads(Path(file).read_text())
        rows = list(entries.values())
    else:
        revision = "local"
        root = Path(location).expanduser().resolve()
        rows = []
        for path in sorted(root.glob("data/**/*.parquet")):
            match = PATH_PATTERN.search(str(path.relative_to(root)))
            if not match:
                continue
            frame = pq.ParquetFile(path).read(columns=["season", "league_id", "league_name", "team_level", "team_id", "team_name"]).to_pandas()
            if frame.empty:
                continue
            row = frame.iloc[0].to_dict()
            row[match[4]] = str(path.relative_to(root))
            rows.append(row)
    if not rows:
        raise ValueError("No game-log tables found in this source.")
    return pd.DataFrame(rows), revision


@st.cache_data(ttl=900, show_spinner=False, max_entries=12)
def load_partition(source, location, revision, paths, kind, token=None):
    root = Path(location).expanduser().resolve() if source != "Hugging Face" else None
    relatives = sorted(set(paths))
    if not all(PATH_PATTERN.fullmatch(r) for r in relatives):
        raise ValueError("The catalog contains an unsupported table path")

    def read(relative):
        if source == "Hugging Face":
            file = hf_hub_download(location, relative, repo_type="dataset", revision=revision, token=token)
        else:
            file = root / relative
        return pq.ParquetFile(file).read().to_pandas()
    # Several seasons mean many small files; fetch them concurrently.
    with ThreadPoolExecutor(max_workers=8) as pool:
        frames = list(pool.map(read, relatives))
    return clean_data(pd.concat(frames, ignore_index=True) if frames else pd.DataFrame(), kind)


PITCH_PATTERN = re.compile(r"pitches/season[-=](\d+)/league[-=](\d+)/(\d{4}-\d{2})\.parquet$")


FIELDING_PATTERN = re.compile(r"data/season[-=](\d+)/league[-=](\d+)/team[-=](\d+)/fielding\.parquet$")
FIELDING_COLUMNS = ["season", "team_id", "game_pk", "game_date", "game_type", "player_id", "player_full_name", "player_position",
                    "fielding_GS", "fielding_A", "fielding_PO", "fielding_E", "fielding_TC", "fielding_PB", "fielding_PK", "fielding_SB", "fielding_CS"]


@st.cache_data(ttl=900, show_spinner=False)
def dataset_files(source, location, revision, token=None):
    """Every Parquet file a source holds, for this revision."""
    if source == "Hugging Face":
        return tuple(HfApi(token=token).list_repo_files(location, repo_type="dataset", revision=revision))
    root = Path(location).expanduser().resolve()
    return tuple(str(p.relative_to(root)) for p in root.glob("**/*.parquet"))


def pitch_paths(source, location, revision, token=None):
    """The pitch-table files a source holds: () when it has none."""
    return tuple(sorted(f for f in dataset_files(source, location, revision, token) if PITCH_PATTERN.fullmatch(f)))


def fielding_paths(source, location, revision, token=None):
    """The fielding-table files a source holds: () when it has none."""
    return tuple(sorted(f for f in dataset_files(source, location, revision, token) if FIELDING_PATTERN.fullmatch(f)))


def league_pitch_paths(paths, seasons, league_id, pattern=PITCH_PATTERN):
    """Files of one league across a season range (pitch files by default; pass FIELDING_PATTERN for fielding)."""
    keep = []
    for path in paths:
        season, league = pattern.fullmatch(path).groups()[:2]
        if seasons[0] <= int(season) <= seasons[1] and int(league) == int(league_id):
            keep.append(path)
    return tuple(keep)


@st.cache_data(ttl=3600, show_spinner=False, max_entries=4)
def load_fielding(source, location, revision, relatives, token=None):
    """Fielding lines (one row per player and game) for these files, with only the columns the scouting tab reads."""
    def read(relative):
        if not FIELDING_PATTERN.fullmatch(relative):
            raise ValueError("Unsupported fielding table path")
        file = hf_hub_download(location, relative, repo_type="dataset", revision=revision, token=token) if source == "Hugging Face" \
            else Path(location).expanduser().resolve() / relative
        handle = pq.ParquetFile(file)
        return handle.read(columns=[c for c in FIELDING_COLUMNS if c in handle.schema_arrow.names]).to_pandas()
    with ThreadPoolExecutor(max_workers=8) as pool:
        frames = [f for f in pool.map(read, relatives) if not f.empty]
    if not frames:
        return pd.DataFrame(columns=FIELDING_COLUMNS)
    out = pd.concat(frames, ignore_index=True)
    for column in FIELDING_COLUMNS[8:]:
        out[column] = pd.to_numeric(out.get(column), errors="coerce")
    out["game_date"] = pd.to_datetime(out["game_date"], errors="coerce")
    return out.drop_duplicates(["game_pk", "team_id", "player_id"], keep="last")


def _pitch_file(source, location, revision, relative, token):
    if not PITCH_PATTERN.fullmatch(relative):
        raise ValueError("Unsupported pitch table path")
    if source == "Hugging Face":
        return hf_hub_download(location, relative, repo_type="dataset", revision=revision, token=token)
    return Path(location).expanduser().resolve() / relative


@st.cache_data(ttl=3600, show_spinner=False, max_entries=48)
def pitch_month(source, location, revision, relative, token=None):
    """One league-month as small count tables (one row per game and player), so a whole league stays in memory."""
    file = pq.ParquetFile(_pitch_file(source, location, revision, relative, token))
    frame = file.read(columns=[c for c in READ_COLUMNS if c in file.schema_arrow.names]).to_pandas()
    return {"pitcher": additive(frame, ["game_pk", "pitcher_id"]), "batter": additive(frame, ["game_pk", "batter_id"])}


@st.cache_data(ttl=3600, show_spinner=False, max_entries=6)
def player_pitches(source, location, revision, relatives, player_id, role, token=None):
    """Every pitch one player threw (role "pitcher") or faced ("batter") in these files, all columns."""
    column = "pitcher_id" if role == "pitcher" else "batter_id"
    frames = [pq.read_table(_pitch_file(source, location, revision, r, token), filters=[(column, "=", int(player_id))]).to_pandas()
              for r in relatives]
    frames = [f for f in frames if not f.empty]
    if not frames:
        return pd.DataFrame(columns=["game_pk", "game_date", column])
    out = pd.concat(frames, ignore_index=True)
    out = out.reindex(columns=list(dict.fromkeys([*out.columns, *LAB_COLUMNS])))
    out["game_date"] = pd.to_datetime(out["game_date"], errors="coerce")
    return out.sort_values(["game_date", "game_pk", "at_bat_index", "event_index"]).reset_index(drop=True)


@st.cache_data(ttl=900, show_spinner=False, max_entries=8)
def league_pitch_rates(source, location, revision, files, role, games, players, token=None):
    """Pitch rates per player for the games and players in view; None when none of those games has pitch rows."""
    months = []
    for file in files:
        lines = pitch_month(source, location, revision, file, token)[role]
        months.append(lines[lines.index.get_level_values("game_pk").isin(games)])
    lines = combine(months, level=[1])
    if lines.empty:
        return None
    table = rates(lines).drop(columns=BOX_SCORE_KEYS)
    return table[table.index.isin(players)]


def clear_pitch_caches():
    """Forget every pitch table read so far (the Refresh source button): a local folder keeps one revision name."""
    for cached in (dataset_files, pitch_month, player_pitches, league_pitch_rates, load_fielding):
        cached.clear()
