import re
from typing import Dict, List, Optional


_TIME_FOLLOW_UP_KEYWORDS = ("多久", "多长时间", "耗时", "时间")
_ROUTE_FOLLOW_UP_KEYWORDS = ("怎么坐", "怎么去", "坐什么车", "路线")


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
        "可以",
        "？",
        "?",
    ]:
        if value.endswith(suffix):
            value = value[: -len(suffix)]

    return value.strip(" ，,。.")


def detect_travel_query(question: str) -> Optional[Dict]:
    """
    识别：
    - 从A到B需要多久
    - 从A到B怎么坐车
    - 从A到B怎么走
    """
    q = question.strip()

    # “从”是常见但非必需的口语前缀。例如“北碚公交车站到白马桥
    # 怎么坐车”与“从北碚公交车站到白马桥怎么坐车”应走同一条
    # 结构化公交查询，而不能退回到通用 RAG。
    patterns = [
        r"(?:从)?(.+?)到(.+?)(需要多久|要多久|大概要多久|大约多久|多久)",
        r"(?:从)?(.+?)到(.+?)(怎么坐车|怎么走|怎么去|如何坐车|如何去|坐什么车)",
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


def detect_travel_follow_up(
    question: str,
    history: List[Dict[str, str]],
) -> Optional[Dict]:
    """Resolve a short travel follow-up from the immediately preceding user turn.

    A question such as “大概需要多久” has no origin or destination on its own.
    It may inherit those two values only when the prior user question was a
    recognised travel query. Restricting this to the latest user turn avoids
    accidentally carrying a route from an unrelated earlier topic.
    """
    compact_question = re.sub(r"\s+", "", str(question or ""))
    if not compact_question or len(compact_question) > 20:
        return None

    if any(keyword in compact_question for keyword in _TIME_FOLLOW_UP_KEYWORDS):
        intent = "travel_time"
    elif any(keyword in compact_question for keyword in _ROUTE_FOLLOW_UP_KEYWORDS):
        intent = "route_plan"
    else:
        return None

    previous_question = next(
        (
            str(item.get("content", "")).strip()
            for item in reversed(history)
            if item.get("role") == "user" and str(item.get("content", "")).strip()
        ),
        "",
    )
    previous_intent = detect_travel_query(previous_question)
    if not previous_intent:
        return None

    return {
        "intent": intent,
        "origin": previous_intent["origin"],
        "destination": previous_intent["destination"],
        "inherited_from_history": True,
    }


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
