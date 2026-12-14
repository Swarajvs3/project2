import sqlite3
from contextlib import closing

from .config import DB_PATH
from .features import SENSORS

SCHEMA = f"""
CREATE TABLE IF NOT EXISTS readings (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    ts TEXT NOT NULL,
    machine_id TEXT NOT NULL,
    {", ".join(f"{s} REAL" for s in SENSORS)},
    probability REAL NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_readings_machine ON readings (machine_id, id);

CREATE TABLE IF NOT EXISTS alerts (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    ts TEXT NOT NULL,
    machine_id TEXT NOT NULL,
    probability REAL NOT NULL,
    message TEXT NOT NULL,
    channels TEXT NOT NULL
);
"""


def connect() -> sqlite3.Connection:
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB_PATH, timeout=10)
    conn.row_factory = sqlite3.Row
    return conn


def init_db() -> None:
    with closing(connect()) as conn:
        conn.execute("PRAGMA journal_mode=WAL")
        conn.executescript(SCHEMA)


def insert_readings(conn: sqlite3.Connection, ts: str, rows: list[dict]) -> None:
    columns = ["ts", "machine_id", *SENSORS, "probability"]
    sql = f"INSERT INTO readings ({', '.join(columns)}) VALUES ({', '.join('?' * len(columns))})"
    values = [(ts, r["machine_id"], *[r[s] for s in SENSORS], r["probability"]) for r in rows]
    conn.executemany(sql, values)
    conn.commit()


def insert_alert(conn: sqlite3.Connection, ts: str, machine_id: str, probability: float,
                 message: str, channels: list[str]) -> None:
    conn.execute(
        "INSERT INTO alerts (ts, machine_id, probability, message, channels) VALUES (?, ?, ?, ?, ?)",
        (ts, machine_id, probability, message, ",".join(channels)),
    )
    conn.commit()


def prune_readings(conn: sqlite3.Connection, keep_rows: int) -> None:
    conn.execute("DELETE FROM readings WHERE id <= (SELECT MAX(id) FROM readings) - ?", (keep_rows,))
    conn.commit()


def latest_per_machine(conn: sqlite3.Connection) -> list[dict]:
    sql = """
        SELECT r.* FROM readings r
        JOIN (SELECT machine_id, MAX(id) AS id FROM readings GROUP BY machine_id) latest
          ON r.id = latest.id
        ORDER BY r.machine_id
    """
    return [dict(row) for row in conn.execute(sql)]


def machine_history(conn: sqlite3.Connection, machine_id: str, limit: int) -> list[dict]:
    sql = """
        SELECT * FROM (SELECT * FROM readings WHERE machine_id = ? ORDER BY id DESC LIMIT ?)
        ORDER BY id
    """
    return [dict(row) for row in conn.execute(sql, (machine_id, limit))]


def recent_alerts(conn: sqlite3.Connection, limit: int) -> list[dict]:
    sql = "SELECT * FROM alerts ORDER BY id DESC LIMIT ?"
    return [dict(row) for row in conn.execute(sql, (limit,))]
