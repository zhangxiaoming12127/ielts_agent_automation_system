from __future__ import annotations

import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Iterable

DB_PATH = Path(__file__).resolve().parent.parent / "ielts_agent.db"


@contextmanager
def get_conn():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    try:
        yield conn
        conn.commit()
    finally:
        conn.close()


def execute(sql: str, params: Iterable[Any] = ()) -> int:
    with get_conn() as conn:
        cur = conn.execute(sql, tuple(params))
        return int(cur.lastrowid)


def executemany(sql: str, rows: Iterable[Iterable[Any]]) -> None:
    with get_conn() as conn:
        conn.executemany(sql, rows)


def query_one(sql: str, params: Iterable[Any] = ()) -> dict[str, Any] | None:
    with get_conn() as conn:
        row = conn.execute(sql, tuple(params)).fetchone()
        return dict(row) if row else None


def query_all(sql: str, params: Iterable[Any] = ()) -> list[dict[str, Any]]:
    with get_conn() as conn:
        rows = conn.execute(sql, tuple(params)).fetchall()
        return [dict(r) for r in rows]


def init_db() -> None:
    with get_conn() as conn:
        conn.executescript(
            """
            PRAGMA journal_mode=WAL;

            CREATE TABLE IF NOT EXISTS profile (
                id INTEGER PRIMARY KEY CHECK (id = 1),
                target_band REAL NOT NULL DEFAULT 7.0,
                exam_date TEXT,
                minutes_per_day INTEGER NOT NULL DEFAULT 90,
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            );

            CREATE TABLE IF NOT EXISTS skill_scores (
                skill TEXT PRIMARY KEY,
                band REAL NOT NULL,
                confidence REAL NOT NULL DEFAULT 0.4,
                updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            );

            CREATE TABLE IF NOT EXISTS tasks (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                date TEXT NOT NULL,
                skill TEXT NOT NULL,
                task_type TEXT NOT NULL,
                title TEXT NOT NULL,
                description TEXT NOT NULL,
                duration_min INTEGER NOT NULL,
                priority INTEGER NOT NULL DEFAULT 3,
                status TEXT NOT NULL DEFAULT 'open',
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                completed_at TEXT
            );

            CREATE TABLE IF NOT EXISTS submissions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                task_id INTEGER,
                skill TEXT NOT NULL,
                prompt TEXT NOT NULL,
                content TEXT NOT NULL,
                band_estimate REAL NOT NULL,
                feedback_json TEXT NOT NULL,
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY(task_id) REFERENCES tasks(id)
            );

            CREATE TABLE IF NOT EXISTS vocab_cards (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                word TEXT NOT NULL UNIQUE,
                meaning TEXT NOT NULL,
                example TEXT,
                interval_days INTEGER NOT NULL DEFAULT 0,
                ease REAL NOT NULL DEFAULT 2.5,
                reps INTEGER NOT NULL DEFAULT 0,
                lapses INTEGER NOT NULL DEFAULT 0,
                due_date TEXT NOT NULL,
                last_reviewed TEXT,
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            );

            CREATE TABLE IF NOT EXISTS reviews (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                vocab_card_id INTEGER NOT NULL,
                quality INTEGER NOT NULL,
                reviewed_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                next_due_date TEXT NOT NULL,
                FOREIGN KEY(vocab_card_id) REFERENCES vocab_cards(id)
            );
            """
        )

        conn.execute(
            """
            INSERT OR IGNORE INTO profile (id, target_band, exam_date, minutes_per_day)
            VALUES (1, 7.0, NULL, 90)
            """
        )

        default_skills = [
            ("listening", 5.5, 0.3),
            ("reading", 5.5, 0.3),
            ("writing_task1", 5.0, 0.3),
            ("writing_task2", 5.0, 0.3),
            ("speaking", 5.0, 0.3),
            ("vocabulary", 5.0, 0.3),
            ("grammar", 5.0, 0.3),
        ]
        conn.executemany(
            """
            INSERT OR IGNORE INTO skill_scores (skill, band, confidence)
            VALUES (?, ?, ?)
            """,
            default_skills,
        )
