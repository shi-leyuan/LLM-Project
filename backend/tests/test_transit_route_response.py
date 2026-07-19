import unittest
from unittest.mock import patch

from services import rag_service
from services.transit_travel_service import format_travel_answer


class TransitRouteResponseTests(unittest.TestCase):
    def test_route_answer_uses_one_station_sequence_for_count_and_list(self):
        answer = format_travel_answer(
            {
                "origin_input": "北碚公交车站",
                "destination_input": "白马桥",
                "origin_candidates": ["北碚公交车站"],
                "destination_candidates": ["白马桥"],
                "best_route": {
                    "line_no": "506",
                    "direction": 0,
                    "origin_station": "北碚公交车站",
                    "destination_station": "白马桥",
                    "stop_count": 3,
                    "stops": [
                        {"stop_no": 1, "stop_name": "北碚公交车站"},
                        {"stop_no": 2, "stop_name": "兼善中学"},
                        {"stop_no": 3, "stop_name": "朝阳桥"},
                        {"stop_no": 4, "stop_name": "白马桥"},
                    ],
                },
                "time_estimate": None,
            }
        )

        self.assertIn("途经 3 站（不含起点、含终点）", answer)
        self.assertIn("含起点和终点共 4 个站点", answer)
        self.assertIn("北碚公交车站 → 兼善中学 → 朝阳桥 → 白马桥", answer)
        self.assertNotIn("14", answer)

    @patch("services.rag_service.append_turn", return_value=2)
    @patch("services.rag_service.get_history", return_value=[])
    @patch("services.rag_service.create_conversation_id", return_value="test-conversation")
    @patch("services.rag_service.format_travel_answer", return_value="结构化结果")
    @patch("services.rag_service.estimate_transit_travel", return_value={})
    def test_route_question_without_from_uses_transit_sql(
        self,
        estimate_transit_travel,
        format_travel_answer,
        _create_conversation_id,
        _get_history,
        _append_turn,
    ):
        result = rag_service.ask_question("北碚公交车站到白马桥怎么坐车")

        estimate_transit_travel.assert_called_once_with(
            origin="北碚公交车站",
            destination="白马桥",
        )
        format_travel_answer.assert_called_once_with({})
        self.assertEqual(result["answer_mode"], "transit_sql_route_plan")
        self.assertEqual(result["llm_mode"], "transit_sql")
        self.assertEqual(result["sources"], [])
        self.assertEqual(result["evaluation"], {
            "faithfulness": 1.0,
            "answer_relevance": 1.0,
            "context_precision": 1.0,
            "context_recall": 1.0,
            "explanation": "本轮回答由公交结构化数据库直接查询生成，按系统规则评分为 100 分。",
        })

    @patch("services.rag_service.append_turn", return_value=4)
    @patch(
        "services.rag_service.get_history",
        return_value=[
            {"role": "user", "content": "从北碚公交车站到白马桥怎么坐车"},
            {"role": "assistant", "content": "可乘坐 506 路。"},
        ],
    )
    @patch("services.rag_service.create_conversation_id", return_value="test-conversation")
    @patch("services.rag_service.format_travel_answer", return_value="结构化时间结果")
    @patch("services.rag_service.estimate_transit_travel", return_value={})
    def test_short_time_follow_up_uses_transit_sql(
        self,
        estimate_transit_travel,
        format_travel_answer,
        _create_conversation_id,
        _get_history,
        _append_turn,
    ):
        result = rag_service.ask_question("大概需要多久")

        estimate_transit_travel.assert_called_once_with(
            origin="北碚公交车站",
            destination="白马桥",
        )
        format_travel_answer.assert_called_once_with({})
        self.assertEqual(result["answer_mode"], "transit_sql_travel_time")
        self.assertEqual(result["sources"], [])
        self.assertTrue(all(
            result["evaluation"][metric] == 1.0
            for metric in ("faithfulness", "answer_relevance", "context_precision", "context_recall")
        ))


if __name__ == "__main__":
    unittest.main()
