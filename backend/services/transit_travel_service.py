from typing import Dict, List, Optional
import statistics

from services.transit_db_service import get_conn


def format_seconds(seconds: Optional[float]) -> str:
    if seconds is None:
        return "未知"

    seconds = int(round(seconds))

    if seconds < 0:
        return "未知"

    h = seconds // 3600
    m = (seconds % 3600) // 60
    s = seconds % 60

    if h > 0:
        return f"{h}小时{m}分{s}秒"

    if m > 0:
        return f"{m}分{s}秒"

    return f"{s}秒"


def _deduplicate(items: List[str]) -> List[str]:
    seen = set()
    result = []

    for item in items:
        item = str(item).strip()

        if not item:
            continue

        if item in seen:
            continue

        seen.add(item)
        result.append(item)

    return result


def find_station_candidates(name: str, limit: int = 10) -> List[str]:
    """
    根据用户输入的站点名，在 bus_stops 和 ride_records 中做简单模糊匹配。
    例如：
    用户输入：两江名居
    数据中可能是：两江名居C区
    """
    name = str(name).strip()

    if not name:
        return []

    like = f"%{name}%"

    candidates = []

    with get_conn() as conn:
        # 先查线路站点表
        rows = conn.execute(
            """
            SELECT DISTINCT stop_name AS name
            FROM bus_stops
            WHERE stop_name = ?
               OR stop_name LIKE ?
            LIMIT 50
            """,
            (name, like),
        ).fetchall()

        candidates.extend([row["name"] for row in rows])

        # 再查乘车记录中的上车站
        rows = conn.execute(
            """
            SELECT DISTINCT board_station AS name
            FROM ride_records
            WHERE board_station = ?
               OR board_station LIKE ?
            LIMIT 50
            """,
            (name, like),
        ).fetchall()

        candidates.extend([row["name"] for row in rows])

        # 再查乘车记录中的下车站
        rows = conn.execute(
            """
            SELECT DISTINCT alight_station AS name
            FROM ride_records
            WHERE alight_station = ?
               OR alight_station LIKE ?
            LIMIT 50
            """,
            (name, like),
        ).fetchall()

        candidates.extend([row["name"] for row in rows])

    candidates = _deduplicate(candidates)

    def score_station(station: str):
        if station == name:
            return (0, len(station))

        if station.startswith(name):
            return (1, len(station))

        if name in station:
            return (2, len(station))

        if station in name:
            return (3, len(station))

        return (9, len(station))

    candidates.sort(key=score_station)

    return candidates[:limit]


def find_direct_routes(origin: str, destination: str) -> Dict:
    """
    查询从 origin 到 destination 的直达线路。
    判断条件：
    1. 两个站在同一个 line_no + direction 下
    2. 终点 stop_no > 起点 stop_no
    """
    origin_candidates = find_station_candidates(origin)
    dest_candidates = find_station_candidates(destination)

    if not origin_candidates:
        return {
            "found": False,
            "reason": f"未找到与起点“{origin}”匹配的站点。",
            "origin_candidates": [],
            "destination_candidates": dest_candidates,
            "routes": [],
        }

    if not dest_candidates:
        return {
            "found": False,
            "reason": f"未找到与终点“{destination}”匹配的站点。",
            "origin_candidates": origin_candidates,
            "destination_candidates": [],
            "routes": [],
        }

    origin_placeholders = ",".join(["?"] * len(origin_candidates))
    dest_placeholders = ",".join(["?"] * len(dest_candidates))

    sql = f"""
    SELECT
        a.line_no,
        a.direction,
        a.stop_no AS origin_stop_no,
        a.stop_name AS origin_station,
        b.stop_no AS dest_stop_no,
        b.stop_name AS destination_station
    FROM bus_stops a
    JOIN bus_stops b
      ON a.line_no = b.line_no
     AND a.direction = b.direction
    WHERE a.stop_name IN ({origin_placeholders})
      AND b.stop_name IN ({dest_placeholders})
      AND b.stop_no > a.stop_no
    ORDER BY
        CAST(a.line_no AS INTEGER),
        a.direction,
        b.stop_no - a.stop_no
    """

    params = origin_candidates + dest_candidates

    routes = []

    with get_conn() as conn:
        rows = conn.execute(sql, params).fetchall()

        for row in rows:
            line_no = row["line_no"]
            direction = row["direction"]
            origin_stop_no = row["origin_stop_no"]
            dest_stop_no = row["dest_stop_no"]

            stop_rows = conn.execute(
                """
                SELECT stop_no, stop_name, lng, lat
                FROM bus_stops
                WHERE line_no = ?
                  AND direction = ?
                  AND stop_no BETWEEN ? AND ?
                ORDER BY stop_no
                """,
                (line_no, direction, origin_stop_no, dest_stop_no),
            ).fetchall()

            stops = [
                {
                    "stop_no": s["stop_no"],
                    "stop_name": s["stop_name"],
                    "lng": s["lng"],
                    "lat": s["lat"],
                }
                for s in stop_rows
            ]

            routes.append(
                {
                    "line_no": line_no,
                    "direction": direction,
                    "origin_station": row["origin_station"],
                    "destination_station": row["destination_station"],
                    "origin_stop_no": origin_stop_no,
                    "destination_stop_no": dest_stop_no,
                    "stop_count": int(dest_stop_no - origin_stop_no),
                    "stops": stops,
                }
            )

    if not routes:
        return {
            "found": False,
            "reason": f"未找到从“{origin}”到“{destination}”的直达线路。",
            "origin_candidates": origin_candidates,
            "destination_candidates": dest_candidates,
            "routes": [],
        }

    # 优先推荐经过站数最少的路线
    routes.sort(key=lambda x: x["stop_count"])

    return {
        "found": True,
        "origin_candidates": origin_candidates,
        "destination_candidates": dest_candidates,
        "routes": routes,
    }


def _time_stats(times: List[int]) -> Optional[Dict]:
    times = [
        int(t)
        for t in times
        if t is not None and int(t) > 0 and int(t) <= 3 * 3600
    ]

    if not times:
        return None

    times.sort()

    avg_seconds = sum(times) / len(times)
    median_seconds = statistics.median(times)

    return {
        "sample_count": len(times),
        "avg_seconds": avg_seconds,
        "median_seconds": median_seconds,
        "min_seconds": min(times),
        "max_seconds": max(times),
        "avg_text": format_seconds(avg_seconds),
        "median_text": format_seconds(median_seconds),
        "min_text": format_seconds(min(times)),
        "max_text": format_seconds(max(times)),
    }


def estimate_by_exact_od(
    origin_candidates: List[str],
    dest_candidates: List[str],
    line_no: Optional[str] = None,
    direction: Optional[int] = None,
) -> Optional[Dict]:
    """
    优先使用真实 OD 乘车记录：
    board_station -> alight_station
    """
    if not origin_candidates or not dest_candidates:
        return None

    origin_placeholders = ",".join(["?"] * len(origin_candidates))
    dest_placeholders = ",".join(["?"] * len(dest_candidates))

    params = origin_candidates + dest_candidates

    sql = f"""
    SELECT travel_time_seconds
    FROM ride_records
    WHERE board_station IN ({origin_placeholders})
      AND alight_station IN ({dest_placeholders})
      AND travel_time_seconds IS NOT NULL
      AND travel_time_seconds > 0
    """

    if line_no is not None:
        sql += " AND line_no = ?"
        params.append(str(line_no))

    if direction is not None:
        sql += " AND direction = ?"
        params.append(int(direction))

    with get_conn() as conn:
        rows = conn.execute(sql, params).fetchall()

    times = [row["travel_time_seconds"] for row in rows]
    stats = _time_stats(times)

    if not stats:
        return None

    stats["method"] = "exact_od"
    stats["method_name"] = "完全相同起终点的历史乘车记录"

    if line_no is not None:
        stats["line_no"] = line_no

    if direction is not None:
        stats["direction"] = direction

    return stats


def estimate_by_stop_count(route: Dict) -> Optional[Dict]:
    """
    如果没有完全相同 OD 的历史样本，则退化为：
    同线路同方向历史记录的 每站平均耗时 × 当前经过站数。
    """
    line_no = route.get("line_no")
    direction = route.get("direction")
    stop_count = int(route.get("stop_count", 0) or 0)

    if not line_no or stop_count <= 0:
        return None

    with get_conn() as conn:
        rows = conn.execute(
            """
            SELECT travel_time_seconds, stop_count
            FROM ride_records
            WHERE line_no = ?
              AND direction = ?
              AND travel_time_seconds IS NOT NULL
              AND travel_time_seconds > 0
              AND stop_count IS NOT NULL
              AND stop_count > 0
            """,
            (str(line_no), int(direction)),
        ).fetchall()

    per_stop_times = []

    for row in rows:
        total_seconds = row["travel_time_seconds"]
        record_stop_count = row["stop_count"]

        if not total_seconds or not record_stop_count:
            continue

        if total_seconds <= 0 or record_stop_count <= 0:
            continue

        per_stop = total_seconds / record_stop_count

        # 简单过滤异常值：每站小于 20 秒或大于 10 分钟的不要
        if 20 <= per_stop <= 600:
            per_stop_times.append(per_stop)

    if not per_stop_times:
        return None

    median_per_stop = statistics.median(per_stop_times)
    avg_per_stop = sum(per_stop_times) / len(per_stop_times)

    estimated_seconds = median_per_stop * stop_count

    return {
        "method": "stop_count_estimate",
        "method_name": "同线路同方向历史每站耗时估计",
        "sample_count": len(per_stop_times),
        "line_no": line_no,
        "direction": direction,
        "stop_count": stop_count,
        "median_per_stop_seconds": median_per_stop,
        "avg_per_stop_seconds": avg_per_stop,
        "estimated_seconds": estimated_seconds,
        "estimated_text": format_seconds(estimated_seconds),
    }


def estimate_transit_travel(origin: str, destination: str) -> Dict:
    """
    综合查询：
    1. 查直达路线
    2. 查真实 OD 历史乘车时间
    3. 无真实 OD 时，用同线路同方向每站耗时估计
    """
    route_result = find_direct_routes(origin, destination)

    origin_candidates = route_result.get("origin_candidates") or find_station_candidates(origin)
    dest_candidates = route_result.get("destination_candidates") or find_station_candidates(destination)

    best_route = None
    routes = route_result.get("routes", [])

    if routes:
        best_route = routes[0]

    # 先查与推荐路线一致的完全 OD 历史样本
    time_estimate = None

    if best_route:
        time_estimate = estimate_by_exact_od(
            origin_candidates=origin_candidates,
            dest_candidates=dest_candidates,
            line_no=best_route.get("line_no"),
            direction=best_route.get("direction"),
        )

    # 如果同线路同方向没有，再查所有线路中的完全 OD 历史样本
    if time_estimate is None:
        time_estimate = estimate_by_exact_od(
            origin_candidates=origin_candidates,
            dest_candidates=dest_candidates,
        )

    # 如果完全 OD 没有，再按站数估计
    if time_estimate is None and best_route:
        time_estimate = estimate_by_stop_count(best_route)

    return {
        "origin_input": origin,
        "destination_input": destination,
        "origin_candidates": origin_candidates,
        "destination_candidates": dest_candidates,
        "has_direct_route": route_result.get("found", False),
        "route_reason": route_result.get("reason"),
        "routes": routes,
        "best_route": best_route,
        "time_estimate": time_estimate,
    }


def format_travel_answer(result: Dict) -> str:
    origin = result.get("origin_input", "")
    destination = result.get("destination_input", "")

    best_route = result.get("best_route")
    time_estimate = result.get("time_estimate")

    if not result.get("origin_candidates"):
        return f"没有在已导入的数据中找到与“{origin}”匹配的站点，请检查站点名称是否正确。"

    if not result.get("destination_candidates"):
        return f"没有在已导入的数据中找到与“{destination}”匹配的站点，请检查站点名称是否正确。"

    parts = []

    if best_route:
        line_no = best_route["line_no"]
        direction = best_route["direction"]
        origin_station = best_route["origin_station"]
        destination_station = best_route["destination_station"]
        stop_count = best_route["stop_count"]
        stops = best_route["stops"]

        stop_names = [s["stop_name"] for s in stops]

        parts.append(
            f"从{origin_station}到{destination_station}可以乘坐 {line_no} 路，方向为 {direction}。"
        )

        parts.append(
            f"该路线共经过 {stop_count} 站，站点顺序为："
        )

        parts.append(" → ".join(stop_names))

    else:
        reason = result.get("route_reason") or "未找到直达线路。"
        parts.append(reason)

    if time_estimate:
        method = time_estimate.get("method")

        if method == "exact_od":
            parts.append(
                f"根据历史乘车记录，共找到 {time_estimate['sample_count']} 条相同起终点样本。"
            )

            parts.append(
                f"中位乘车时间约为 {time_estimate['median_text']}，"
                f"平均乘车时间约为 {time_estimate['avg_text']}。"
            )

            parts.append(
                f"历史样本中最快约 {time_estimate['min_text']}，"
                f"最慢约 {time_estimate['max_text']}。"
            )

            parts.append(
                f"因此正常情况下，从{origin}到{destination}大约需要 {time_estimate['median_text']} 左右。"
            )

        elif method == "stop_count_estimate":
            parts.append(
                "没有找到完全相同起终点的历史乘车样本，因此使用同线路同方向的历史每站耗时进行估计。"
            )

            parts.append(
                f"根据 {time_estimate['sample_count']} 条同线路同方向历史记录估算，"
                f"该路线大约需要 {time_estimate['estimated_text']}。"
            )

        else:
            parts.append("已找到路线，但暂时无法估计乘车时间。")

    else:
        parts.append(
            "目前没有足够的真实乘车记录用于估计时间。请先上传并导入包含“预测乘车时间”的乘车记录文件。"
        )

    return "\n\n".join(parts)