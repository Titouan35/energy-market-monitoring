"""SQLite storage and deduplication for signals."""

import csv
import sqlite3
from pathlib import Path
from typing import List, Optional

from energy_watch.models import Signal


SCHEMA = """
CREATE TABLE IF NOT EXISTS signals (
    id TEXT PRIMARY KEY,
    collection_date TEXT,
    publication_date TEXT,
    company TEXT,
    title TEXT,
    signal_type TEXT,
    sector TEXT,
    location TEXT,
    source TEXT,
    url TEXT,
    summary TEXT,
    keywords_detected TEXT,
    seniority TEXT,
    score_career REAL,
    score_recruitment REAL,
    score_market REAL,
    score_global REAL,
    ai_comment TEXT,
    recommended_action TEXT,
    raw_content TEXT,
    is_duplicate INTEGER DEFAULT 0
);
"""


class SignalDB:
    """Persist and deduplicate signals in SQLite."""

    def __init__(self, db_path: str):
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._conn = sqlite3.connect(str(self.db_path))
        self._conn.row_factory = sqlite3.Row
        self._conn.execute(SCHEMA)
        self._conn.commit()

    def save_signals(self, signals: List[Signal]) -> tuple[int, int]:
        """Insert new signals, skip duplicates. Returns (inserted, skipped)."""
        inserted, skipped = 0, 0
        for sig in signals:
            if not sig.id:
                continue
            existing = self._conn.execute(
                "SELECT id FROM signals WHERE id = ?", (sig.id,)
            ).fetchone()
            if existing:
                skipped += 1
                continue
            self._conn.execute(
                """INSERT INTO signals VALUES (
                    ?, ?, ?, ?, ?, ?, ?, ?, ?, ?,
                    ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?
                )""",
                (
                    sig.id, sig.collection_date, sig.publication_date,
                    sig.company, sig.title, sig.signal_type,
                    sig.sector, sig.location, sig.source, sig.url,
                    sig.summary, sig.keywords_detected, sig.seniority,
                    sig.score_career, sig.score_recruitment, sig.score_market,
                    sig.score_global, sig.ai_comment, sig.recommended_action,
                    sig.raw_content, int(sig.is_duplicate),
                ),
            )
            inserted += 1
        self._conn.commit()
        return inserted, skipped

    def load_all(self) -> List[Signal]:
        rows = self._conn.execute(
            "SELECT * FROM signals ORDER BY score_global DESC"
        ).fetchall()
        return [self._row_to_signal(r) for r in rows]

    def load_recent(self, date_str: str) -> List[Signal]:
        rows = self._conn.execute(
            "SELECT * FROM signals WHERE collection_date >= ? ORDER BY score_global DESC",
            (date_str,),
        ).fetchall()
        return [self._row_to_signal(r) for r in rows]

    def _row_to_signal(self, row: sqlite3.Row) -> Signal:
        return Signal(
            id=row["id"],
            collection_date=row["collection_date"],
            publication_date=row["publication_date"],
            company=row["company"],
            title=row["title"],
            signal_type=row["signal_type"],
            sector=row["sector"],
            location=row["location"],
            source=row["source"],
            url=row["url"],
            summary=row["summary"],
            keywords_detected=row["keywords_detected"],
            seniority=row["seniority"],
            score_career=row["score_career"] or 0.0,
            score_recruitment=row["score_recruitment"] or 0.0,
            score_market=row["score_market"] or 0.0,
            score_global=row["score_global"] or 0.0,
            ai_comment=row["ai_comment"] or "",
            recommended_action=row["recommended_action"] or "surveiller",
            raw_content=row["raw_content"] or "",
            is_duplicate=bool(row["is_duplicate"]),
        )

    def close(self):
        self._conn.close()


def export_to_csv(signals: List[Signal], csv_path: str):
    """Export signals to CSV for quick inspection."""
    Path(csv_path).parent.mkdir(parents=True, exist_ok=True)
    if not signals:
        return
    fields = [f for f in signals[0].__dataclass_fields__]
    with open(csv_path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fields)
        writer.writeheader()
        for sig in signals:
            writer.writerow({k: getattr(sig, k) for k in fields})


def deduplicate_in_memory(signals: List[Signal]) -> List[Signal]:
    """Remove duplicates based on signal ID, keeping first occurrence."""
    seen = set()
    result = []
    for sig in signals:
        if sig.id not in seen:
            seen.add(sig.id)
            result.append(sig)
        else:
            sig.is_duplicate = True
    return result
