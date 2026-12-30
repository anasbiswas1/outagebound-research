"""The daily load profile (Section 8.1): its shape from the public Telecom Italia records for Milan, mapped from
neighbouring grid squares to the seven cells, with a synthetic profile as the fallback.

Milan is divided into 100 x 100 squares of about 235 m. The busiest 2 x 2 block of squares over one week becomes the
centre cell; the six neighbours are the 2 x 2 blocks about 500 m away in the six hexagonal directions, in the order of
the model's cells. A cell's activity is the internet activity of its four squares summed over country codes, every
10 minutes, resampled to 15-minute windows and divided by the cell's weekly median. A crowd event is a window whose
activity is at least CROWD_FACTOR times the cell's median at the same time of day over the week.

Data: Telecom Italia, Telecommunications - SMS, Call, Internet - MI, Harvard Dataverse, doi:10.7910/DVN/EGZHFV.
Licence ODbL 1.0; source credit "from BigDataChallenge contest".
"""
from __future__ import annotations

import io
import json
import re
import urllib.error
import urllib.request
import zipfile
from pathlib import Path

import numpy as np

DATAVERSE = "https://dataverse.harvard.edu"
DOI = "doi:10.7910/DVN/EGZHFV"
CREDIT = ("Telecom Italia, Telecommunications - SMS, Call, Internet - MI, Harvard Dataverse, doi:10.7910/DVN/EGZHFV; "
          "from BigDataChallenge contest (http://www.telecomitalia.com/tit/en/bigdatachallenge.html); licence ODbL 1.0")
DAYS = ["2013-11-04", "2013-11-05", "2013-11-06", "2013-11-07", "2013-11-08", "2013-11-09", "2013-11-10"]
GRID = 100
OFFSETS = [(0, 0), (2, 0), (1, 2), (-1, 2), (-2, 0), (-1, -2), (1, -2)]   # squares; cell order of world_twin.CELLS
CROWD_FACTOR = 1.8
WINDOWS_PER_DAY = 96


def _get(url: str, timeout: int = 300) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": "outagebound-research"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read()


def file_list():
    meta = json.loads(_get(f"{DATAVERSE}/api/datasets/:persistentId/?persistentId={DOI}"))
    out = []
    for f in meta["data"]["latestVersion"]["files"]:
        df = f.get("dataFile", {})
        out.append((int(df["id"]), df.get("filename") or f.get("label", ""), int(df.get("filesize", 0))))
    return out


def fetch_day(day: str, files, dest: Path) -> Path:
    match = [f for f in files if day in f[1]]
    if not match:
        raise FileNotFoundError(f"no file for {day}")
    fid, name, _ = match[0]
    path = dest / name
    if path.exists() and path.stat().st_size > 0:
        return path
    try:
        data = _get(f"{DATAVERSE}/api/access/datafile/{fid}?format=original")
    except urllib.error.HTTPError:
        data = _get(f"{DATAVERSE}/api/access/datafile/{fid}")
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_bytes(data)
    tmp.rename(path)
    return path


def read_day(path: Path):
    """Square id, time (ms since 1970) and internet activity summed over country codes."""
    import pandas as pd
    raw = path.read_bytes()
    if raw[:2] == b"PK":
        with zipfile.ZipFile(io.BytesIO(raw)) as z:
            raw = z.read(z.namelist()[0])
    first = raw.split(b"\n", 1)[0].decode(errors="ignore")
    header = 0 if re.match(r"^\s*[A-Za-z\"]", first) else None
    df = pd.read_csv(io.BytesIO(raw), sep="\t", header=header)
    df = df.iloc[:, [0, 1, 7]]
    df.columns = ["square", "time", "internet"]
    df["internet"] = pd.to_numeric(df["internet"], errors="coerce").fillna(0.0)
    df = df.dropna(subset=["square", "time"])
    return df.groupby(["square", "time"], as_index=False)["internet"].sum()


def squares_of_block(row: int, col: int):
    return [r * GRID + c + 1 for r in (row, row + 1) for c in (col, col + 1)]


def build_profile(frames):
    """frames: per-day tables. Returns relative load [7 days x 96, 7 cells], the cell squares and crowd events."""
    import pandas as pd
    df = pd.concat(frames, ignore_index=True)
    weekly = df.groupby("square")["internet"].sum()
    act = np.zeros(GRID * GRID + 1)
    act[weekly.index.astype(int)] = weekly.values
    best, centre = -1.0, None
    for row in range(4, GRID - 5):
        for col in range(4, GRID - 5):
            v = act[squares_of_block(row, col)].sum()
            if v > best:
                best, centre = v, (row, col)
    cells = [squares_of_block(centre[0] + dr, centre[1] + dc) for dc, dr in OFFSETS]
    times = np.sort(df["time"].unique())
    t0 = int(times[0])
    n10 = 7 * 144
    series = np.zeros((n10, 7))
    for c, sq in enumerate(cells):
        sub = df[df["square"].isin(sq)].groupby("time")["internet"].sum()
        idx = ((sub.index.values.astype(np.int64) - t0) // 600_000).astype(int)
        ok = (idx >= 0) & (idx < n10)
        np.add.at(series[:, c], idx[ok], sub.values[ok])
    cum = np.concatenate([np.zeros((1, 7)), np.cumsum(series, axis=0)])          # activity up to each 10-minute edge
    edges10 = np.arange(n10 + 1) * 10.0
    edges15 = np.arange(7 * WINDOWS_PER_DAY + 1) * 15.0
    cum15 = np.stack([np.interp(edges15, edges10, cum[:, c]) for c in range(7)], axis=1)
    win = np.diff(cum15, axis=0)                                                 # [672, 7]
    rel = win / np.maximum(np.median(win, axis=0, keepdims=True), 1e-9)
    return rel, cells, centre


def crowd_events(rel):
    tod = rel.reshape(7, WINDOWS_PER_DAY, -1)
    med = np.median(tod, axis=0, keepdims=True)
    flag = tod >= CROWD_FACTOR * np.maximum(med, 1e-9)
    d, w, c = np.nonzero(flag)
    return [(int(a) * WINDOWS_PER_DAY + int(b), int(cc)) for a, b, cc in zip(d, w, c)]


def synthetic_profile(seed: int):
    """Fallback: a weekday and weekend shape with a lunchtime and an evening peak, per-cell variation and crowd
    events on the large tenant's cells."""
    rng = np.random.default_rng(seed)
    t = np.arange(7 * WINDOWS_PER_DAY)
    hour = (t % WINDOWS_PER_DAY) / 4.0
    day = t // WINDOWS_PER_DAY
    shape = 0.25 + 0.55 * np.exp(-((hour - 12.5) / 3.0) ** 2) + 0.75 * np.exp(-((hour - 19.5) / 2.5) ** 2)
    shape = shape * np.where(day >= 5, 0.85, 1.0)
    rel = shape[:, None] * np.exp(rng.normal(0.0, 0.1, size=(t.size, 7)))
    for _ in range(6):
        start, cell = int(rng.integers(0, t.size - 8)), int(rng.integers(0, 2))
        rel[start:start + int(rng.integers(4, 9)), cell] *= rng.uniform(3.0, 4.5)
    return rel / np.median(rel, axis=0, keepdims=True)


def daily_profile(dest: Path, seed: int):
    """Milan profile when the records can be fetched and read; otherwise the synthetic one, with the reason."""
    dest.mkdir(parents=True, exist_ok=True)
    try:
        files = file_list()
        frames = [read_day(fetch_day(day, files, dest)) for day in DAYS]
        rel, cells, centre = build_profile(frames)
        info = {"source": "milan", "credit": CREDIT, "days": DAYS, "centre_block": centre, "cell_squares": cells}
    except Exception as e:                                         # the network or the file format failed
        rel = synthetic_profile(seed)
        info = {"source": "synthetic", "reason": f"{type(e).__name__}: {e}"[:300]}
    events = crowd_events(rel)
    info.update({"windows": int(rel.shape[0]), "crowd_events": len(events),
                 "peak_to_median": [round(float(v), 3) for v in rel.max(axis=0)],
                 "trough_to_median": [round(float(v), 3) for v in rel.min(axis=0)]})
    return rel, events, info
