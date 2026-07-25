"""Loader for the competition-provided daily OHLCV CSV package."""

from __future__ import annotations

import csv
from pathlib import Path


REQUIRED_COLUMNS = {"date", "open", "high", "low", "close", "volume"}


def load_ohlcv(path: Path, coin: str, days: int = 14) -> list[dict]:
    if not path.exists():
        raise FileNotFoundError(path)
    with path.open(newline="", encoding="utf-8-sig") as stream:
        rows = list(csv.DictReader(stream))
    if not rows or not REQUIRED_COLUMNS.issubset(rows[0]):
        raise ValueError(f"OHLCV CSV must contain {sorted(REQUIRED_COLUMNS)}")
    rows = sorted(rows, key=lambda row: row["date"])[-days:]
    for row in rows:
        for column in REQUIRED_COLUMNS - {"date"}:
            row[column] = float(row[column])
        row["coin"] = coin.upper()
    if len(rows) < 2:
        raise ValueError("OHLCV CSV needs at least two rows")
    return rows

