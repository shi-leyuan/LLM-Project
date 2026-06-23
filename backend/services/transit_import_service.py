import csv
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import pandas as pd

from services.transit_db_service import get_conn


# =========================
# 通用工具函数
# =========================

def read_table_file(file_path: Path) -> pd.DataFrame:
    """
    读取 csv / txt / xlsx / xls 文件。
    当前重点支持：
    1. lines.csv
    2. 乘车记录 txt/csv
    """
    suffix = file_path.suffix.lower()

    if suffix in [".xlsx", ".xls"]:
        return pd.read_excel(file_path)

    if suffix in [".csv", ".txt"]:
        encodings = ["utf-8-sig", "utf-8", "gbk", "gb2312"]

        last_error = None

        for enc in encodings:
            try:
                # 自动推断分隔符，兼容逗号、制表符等
                return pd.read_csv(
                    file_path,
                    encoding=enc,
                    sep=None,
                    engine="python",
                    quoting=csv.QUOTE_MINIMAL,
                )
            except Exception as exc:
                last_error = exc

        raise RuntimeError(f"文件读取失败：{last_error}")

    raise ValueError(f"暂不支持的公交结构化文件类型：{suffix}")


def normalize_columns(df: pd.DataFrame) -> pd.DataFrame:
    """
    统一列名：
    - 去除空格
    - 英文转小写
    - 中文列名保持原样
    """
    rename_map = {}

    for col in df.columns:
        raw = str(col)
        new = raw.strip()

        # 处理 Excel 中 line no 这种列名
        new = new.replace(" ", "_")

        # 英文字段统一小写
        if all(ord(ch) < 128 for ch in new):
            new = new.lower()

        rename_map[col] = new

    return df.rename(columns=rename_map)


def clean_text(value) -> str:
    if pd.isna(value):
        return ""

    return str(value).strip()


def to_int(value, default: Optional[int] = None) -> Optional[int]:
    try:
        if pd.isna(value):
            return default

        return int(float(value))
    except Exception:
        return default


def to_float(value, default: Optional[float] = None) -> Optional[float]:
    try:
        if pd.isna(value):
            return default

        return float(value)
    except Exception:
        return default


def parse_duration_to_seconds(value) -> Optional[int]:
    """
    将乘车时间转成秒。
    支持：
    0:04:56
    00:04:56
    4:56
    296
    """
    if pd.isna(value):
        return None

    text = str(value).strip()

    if not text:
        return None

    try:
        # 纯数字：直接认为是秒
        if text.isdigit():
            return int(text)

        parts = text.split(":")

        if len(parts) == 3:
            h, m, s = [int(float(x)) for x in parts]
            return h * 3600 + m * 60 + s

        if len(parts) == 2:
            m, s = [int(float(x)) for x in parts]
            return m * 60 + s

    except Exception:
        return None

    return None


# =========================
# 文件类型识别
# =========================

def detect_transit_file_type(df: pd.DataFrame) -> str:
    """
    自动识别公交结构化文件类型。
    返回：
    - bus_stops：线路站点表
    - ride_records：乘车记录表
    - unknown：未知
    """
    cols = set(df.columns)

    # 线路站点表字段
    bus_stop_required = {
        "line_no",
        "direction",
        "stop_no",
        "stop_name",
    }

    # 有些原始表可能叫 line no
    if "line_no" in cols and bus_stop_required.issubset(cols):
        return "bus_stops"

    # 乘车记录表字段
    ride_required = {
        "card_id",
        "打卡时间",
        "打卡站点",
        "乘坐方向",
        "乘车线路",
        "预测下车站点",
        "预测下车时刻",
        "预测乘车时间",
    }

    if ride_required.issubset(cols):
        return "ride_records"

    return "unknown"


# =========================
# 导入线路站点表
# =========================

def import_bus_stops(file_id: str, df: pd.DataFrame) -> Dict:
    required = ["line_no", "direction", "stop_no", "stop_name"]

    for col in required:
        if col not in df.columns:
            raise ValueError(f"线路站点表缺少必要字段：{col}")

    rows = []

    for _, row in df.iterrows():
        line_no = clean_text(row.get("line_no"))
        direction = to_int(row.get("direction"))
        stop_no = to_int(row.get("stop_no"))
        stop_name = clean_text(row.get("stop_name"))
        lng = to_float(row.get("lng"))
        lat = to_float(row.get("lat"))

        if not line_no or direction is None or stop_no is None or not stop_name:
            continue

        rows.append(
            (
                file_id,
                line_no,
                direction,
                stop_no,
                stop_name,
                lng,
                lat,
            )
        )

    with get_conn() as conn:
        # 避免同一个文件重复导入
        conn.execute(
            "DELETE FROM bus_stops WHERE source_file_id = ?",
            (file_id,),
        )

        conn.executemany(
            """
            INSERT INTO bus_stops (
                source_file_id,
                line_no,
                direction,
                stop_no,
                stop_name,
                lng,
                lat
            )
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            rows,
        )

        conn.commit()

    return {
        "type": "bus_stops",
        "inserted": len(rows),
    }


# =========================
# 导入乘车记录表
# =========================

def import_ride_records(file_id: str, df: pd.DataFrame) -> Dict:
    required = [
        "card_id",
        "打卡时间",
        "打卡站点",
        "乘坐方向",
        "乘车线路",
        "预测下车站点",
        "预测下车时刻",
        "预测乘车时间",
    ]

    for col in required:
        if col not in df.columns:
            raise ValueError(f"乘车记录表缺少必要字段：{col}")

    rows = []

    for _, row in df.iterrows():
        card_id = clean_text(row.get("card_id"))
        card_kind = clean_text(row.get("card_kind"))

        board_time = clean_text(row.get("打卡时间"))
        board_station = clean_text(row.get("打卡站点"))

        direction = to_int(row.get("乘坐方向"))
        line_no = clean_text(row.get("乘车线路"))

        alight_station = clean_text(row.get("预测下车站点"))
        busid = clean_text(row.get("busid"))

        alight_time = clean_text(row.get("预测下车时刻"))
        travel_time_text = clean_text(row.get("预测乘车时间"))
        travel_time_seconds = parse_duration_to_seconds(travel_time_text)

        stop_count = to_int(row.get("乘车站点数"))

        if not board_station or not alight_station:
            continue

        rows.append(
            (
                file_id,
                card_id,
                card_kind,
                board_time,
                board_station,
                direction,
                line_no,
                alight_station,
                busid,
                alight_time,
                travel_time_text,
                travel_time_seconds,
                stop_count,
            )
        )

    with get_conn() as conn:
        # 避免同一个文件重复导入
        conn.execute(
            "DELETE FROM ride_records WHERE source_file_id = ?",
            (file_id,),
        )

        conn.executemany(
            """
            INSERT INTO ride_records (
                source_file_id,
                card_id,
                card_kind,
                board_time,
                board_station,
                direction,
                line_no,
                alight_station,
                busid,
                alight_time,
                travel_time_text,
                travel_time_seconds,
                stop_count
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            rows,
        )

        conn.commit()

    return {
        "type": "ride_records",
        "inserted": len(rows),
    }


# =========================
# 对外主函数
# =========================

def import_transit_file(file_id: str, file_path: str | Path) -> Dict:
    """
    上传文件后调用这个函数。
    自动识别：
    - 线路站点表
    - 乘车记录表
    并导入对应 SQLite 表。
    """
    path = Path(file_path)

    if not path.exists():
        raise FileNotFoundError(f"文件不存在：{path}")

    df = read_table_file(path)
    df = normalize_columns(df)

    file_type = detect_transit_file_type(df)

    if file_type == "bus_stops":
        result = import_bus_stops(file_id, df)
    elif file_type == "ride_records":
        result = import_ride_records(file_id, df)
    else:
        result = {
            "type": "unknown",
            "inserted": 0,
            "message": "该文件不是已识别的公交线路站点表或乘车记录表。",
            "columns": list(df.columns),
        }

    return result