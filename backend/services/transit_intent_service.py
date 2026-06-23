import re
from typing import Dict, Optional


def _clean_station_name(value: str) -> str:
    value = str(value).strip()

    for suffix in [
        "需要多久",
        "要多久",
        "大概要多久",
        "大约多久",
        "多久",
        "怎么坐车",
        "怎么走",
        "怎么去",
        "如何坐车",
        "如何去",
        "坐什么车",
        "？",
        "?",
    ]:
        value = value.replace(suffix, "")

    return value.strip(" ，,。.")


def detect_travel_query(question: str) -> Optional[Dict]:
    """
    识别：
    - 从A到B需要多久
    - 从A到B怎么坐车
    - 从A到B怎么走
    """
    q = question.strip()

    patterns = [
        r"从(.+?)到(.+?)(需要多久|要多久|大概要多久|大约多久|多久)",
        r"从(.+?)到(.+?)(怎么坐车|怎么走|怎么去|如何坐车|如何去|坐什么车)",
    ]

    for pattern in patterns:
        m = re.search(pattern, q)

        if not m:
            continue

        origin = _clean_station_name(m.group(1))
        destination = _clean_station_name(m.group(2))

        if not origin or not destination:
            continue

        if any(word in q for word in ["多久", "需要多久", "要多久", "大概要多久"]):
            intent = "travel_time"
        else:
            intent = "route_plan"

        return {
            "intent": intent,
            "origin": origin,
            "destination": destination,
        }

    return None


def detect_line_stops_query(question: str) -> Optional[Dict]:
    """
    识别线路站点查询问题。
    示例：
    - 506线路有哪些站点
    - 506路经过哪些站
    - 506公交车有哪些站点
    - 查询506路方向0的站点
    """
    q = question.strip()

    patterns = [
        r"(\d+)\s*线路.*?(站点|站|经过)",
        r"(\d+)\s*路.*?(站点|站|经过)",
        r"(\d+)\s*公交.*?(站点|站|经过)",
        r"查询\s*(\d+)\s*路",
    ]

    line_no = None

    for pattern in patterns:
        m = re.search(pattern, q)

        if m:
            line_no = m.group(1)
            break

    if not line_no:
        return None

    direction = None

    direction_match = re.search(r"方向\s*(\d+)", q)

    if direction_match:
        direction = int(direction_match.group(1))

    return {
        "intent": "line_stops",
        "line_no": line_no,
        "direction": direction,
    }


def detect_transit_intent(question: str) -> Dict:
    """
    公交结构化问答意图识别入口。
    """
    travel_query = detect_travel_query(question)

    if travel_query:
        return travel_query

    line_stops = detect_line_stops_query(question)

    if line_stops:
        return line_stops

    return {
        "intent": "unknown",
    }