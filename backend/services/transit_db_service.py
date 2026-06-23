import sqlite3
from pathlib import Path
from typing import Optional

from core.config import TRANSIT_DB_PATH


def get_conn() -> sqlite3.Connection:
    conn = sqlite3.connect(str(TRANSIT_DB_PATH))
    conn.row_factory = sqlite3.Row
    return conn


def init_transit_db() -> None:
    """
    初始化公交结构化数据库。
    bus_stops：线路站点表
    ride_records：真实乘车记录表
    """
    TRANSIT_DB_PATH.parent.mkdir(parents=True, exist_ok=True)

    with get_conn() as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS bus_stops (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                source_file_id TEXT,
                line_no TEXT NOT NULL,
                direction INTEGER NOT NULL,
                stop_no INTEGER NOT NULL,
                stop_name TEXT NOT NULL,
                lng REAL,
                lat REAL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
            """
        )

        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS ride_records (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                source_file_id TEXT,
                card_id TEXT,
                card_kind TEXT,
                board_time TEXT,
                board_station TEXT NOT NULL,
                direction INTEGER,
                line_no TEXT,
                alight_station TEXT NOT NULL,
                busid TEXT,
                alight_time TEXT,
                travel_time_text TEXT,
                travel_time_seconds INTEGER,
                stop_count INTEGER,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
            """
        )

        conn.execute(
            """
            CREATE INDEX IF NOT EXISTS idx_bus_stops_name
            ON bus_stops(stop_name)
            """
        )

        conn.execute(
            """
            CREATE INDEX IF NOT EXISTS idx_bus_stops_line_direction
            ON bus_stops(line_no, direction, stop_no)
            """
        )

        conn.execute(
            """
            CREATE INDEX IF NOT EXISTS idx_ride_od
            ON ride_records(board_station, alight_station)
            """
        )

        conn.execute(
            """
            CREATE INDEX IF NOT EXISTS idx_ride_line_direction
            ON ride_records(line_no, direction)
            """
        )

        conn.commit()


def clear_transit_data_by_file(file_id: str) -> None:
    """
    删除某个上传文件对应的公交结构化数据。
    后续删除文件时要调用这个函数。
    """
    if not file_id:
        return

    with get_conn() as conn:
        conn.execute("DELETE FROM bus_stops WHERE source_file_id = ?", (file_id,))
        conn.execute("DELETE FROM ride_records WHERE source_file_id = ?", (file_id,))
        conn.commit()


def transit_stats() -> dict:
    """
    查看当前结构化公交数据库中有多少条数据。
    """
    with get_conn() as conn:
        stop_count = conn.execute("SELECT COUNT(*) FROM bus_stops").fetchone()[0]
        ride_count = conn.execute("SELECT COUNT(*) FROM ride_records").fetchone()[0]

    return {
        "bus_stops": stop_count,
        "ride_records": ride_count,
        "db_path": str(TRANSIT_DB_PATH),
    }