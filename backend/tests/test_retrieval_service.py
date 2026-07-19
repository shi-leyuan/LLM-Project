import unittest

from services.retrieval_service import (
    build_embedding_text,
    rerank_and_filter_results,
)


class RetrievalServiceTests(unittest.TestCase):
    def test_embedding_text_includes_source_title(self):
        text = build_embedding_text(
            {
                "file_name": "01_城市公共汽车和电车客运管理规定.pdf",
                "text": "本规定适用于城市公共汽车客运服务。",
            }
        )

        self.assertIn("城市公共汽车和电车客运管理规定", text)
        self.assertIn("本规定适用于", text)

    def test_exact_title_match_beats_unrelated_vector_result(self):
        results = rerank_and_filter_results(
            "管理规定",
            [
                {
                    "file_name": "lines.csv",
                    "text": "line_no：571；stop_name：嘉德大道",
                    "score": 0.56,
                },
                {
                    "file_name": "城市公共汽车和电车客运管理规定.pdf",
                    "text": "本规定适用于城市公共汽车客运服务。",
                    "score": 0.49,
                },
            ],
            top_k=5,
            score_threshold=0.55,
        )

        self.assertEqual(len(results), 2)
        self.assertEqual(results[0]["file_name"], "城市公共汽车和电车客运管理规定.pdf")
        self.assertEqual(results[0]["keyword_score"], 1.0)

    def test_weak_unrelated_results_are_filtered(self):
        results = rerank_and_filter_results(
            "管理规定",
            [
                {
                    "file_name": "lines.csv",
                    "text": "line_no：571；stop_name：嘉德大道",
                    "score": 0.4839,
                }
            ],
            top_k=5,
            score_threshold=0.55,
        )

        self.assertEqual(results, [])


if __name__ == "__main__":
    unittest.main()
