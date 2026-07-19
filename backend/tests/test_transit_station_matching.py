import unittest

from services.transit_intent_service import detect_travel_follow_up, detect_travel_query
from services.transit_travel_service import rank_station_names


class TransitStationMatchingTests(unittest.TestCase):
    def test_detects_route_query_without_from_prefix(self):
        result = detect_travel_query("北碚公交车站到白马桥怎么坐车")

        self.assertEqual(result["intent"], "route_plan")
        self.assertEqual(result["origin"], "北碚公交车站")
        self.assertEqual(result["destination"], "白马桥")

    def test_inherits_stations_for_short_time_follow_up(self):
        result = detect_travel_follow_up(
            "大概需要多久",
            [
                {"role": "user", "content": "从北碚公交车站到白马桥怎么坐车"},
                {"role": "assistant", "content": "可乘坐 506 路。"},
            ],
        )

        self.assertEqual(result["intent"], "travel_time")
        self.assertEqual(result["origin"], "北碚公交车站")
        self.assertEqual(result["destination"], "白马桥")
        self.assertTrue(result["inherited_from_history"])

    def test_removes_can_prefix_from_destination(self):
        result = detect_travel_query("从硚都佳园到嘉瑞大道可以怎么坐车")

        self.assertEqual(result["origin"], "硚都佳园")
        self.assertEqual(result["destination"], "嘉瑞大道")

    def test_accepts_one_character_station_typo(self):
        matches = rank_station_names(
            "蓓都佳园",
            ["硚都佳园", "硚都佳园路口", "嘉瑞大道"],
        )

        self.assertEqual(matches[0]["name"], "硚都佳园")
        self.assertEqual(matches[0]["method"], "fuzzy")

    def test_exact_station_name_beats_partial_match(self):
        matches = rank_station_names(
            "嘉瑞大道",
            ["嘉瑞大道中段", "嘉瑞大道", "嘉瑞大道路口"],
        )

        self.assertEqual(matches[0]["name"], "嘉瑞大道")
        self.assertEqual(matches[0]["method"], "exact")


if __name__ == "__main__":
    unittest.main()
