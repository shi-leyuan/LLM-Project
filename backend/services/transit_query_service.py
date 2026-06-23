from typing import Dict, List, Optional

from services.transit_db_service import get_conn


def get_line_stops(line_no: str, direction: Optional[int] = None) -> Dict:
    """
    查询某条公交线路的完整站点。
    如果 direction 不传，则返回该线路所有方向。
    """
    line_no = str(line_no).strip()

    if not line_no:
        return {
            "line_no": line_no,
            "found": False,
            "message": "线路号不能为空。",
            "directions": [],
        }

    params = [line_no]

    sql = """
    SELECT line_no, direction, stop_no, stop_name, lng, lat
    FROM bus_stops
    WHERE line_no = ?
    """

    if direction is not None:
        sql += " AND direction = ?"
        params.append(direction)

    sql += " ORDER BY direction, stop_no"

    with get_conn() as conn:
        rows = conn.execute(sql, params).fetchall()

    if not rows:
        return {
            "line_no": line_no,
            "found": False,
            "message": f"未查询到 {line_no} 路的站点信息。",
            "directions": [],
        }

    direction_map = {}

    for row in rows:
        d = row["direction"]

        if d not in direction_map:
            direction_map[d] = {
                "direction": d,
                "stops": [],
            }

        direction_map[d]["stops"].append(
            {
                "stop_no": row["stop_no"],
                "stop_name": row["stop_name"],
                "lng": row["lng"],
                "lat": row["lat"],
            }
        )

    directions = list(direction_map.values())

    return {
        "line_no": line_no,
        "found": True,
        "direction_count": len(directions),
        "directions": directions,
    }


def format_line_stops_answer(result: Dict) -> str:
    """
    将线路查询结果格式化为自然语言。
    """
    if not result.get("found"):
        return result.get("message", "未查询到线路信息。")

    line_no = result["line_no"]
    directions = result["directions"]

    parts = [f"根据已导入的线路站点表，{line_no} 路共有 {len(directions)} 个方向。"]

    for d in directions:
        direction = d["direction"]
        stops = d["stops"]

        stop_names = [
            f"{item['stop_no']}. {item['stop_name']}"
            for item in stops
        ]

        parts.append(
            f"\n方向 {direction}，共 {len(stops)} 个站点：\n"
            + "\n".join(stop_names)
        )

    return "\n".join(parts)