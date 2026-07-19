import unittest
from unittest.mock import patch

from services import evaluation_service


class _FakeJudge:
    def __init__(self):
        self.user_prompt = ""

    def generate_custom(self, user_prompt, _system_prompt):
        self.user_prompt = user_prompt
        return """{
          "faithfulness": 0.9,
          "answer_relevance": 0.9,
          "context_precision": 0.8,
          "context_recall": 0.8,
          "explanation": "回答与上下文一致。"
        }"""


class EvaluationServiceTests(unittest.TestCase):
    def test_judge_receives_recent_conversation_for_follow_up(self):
        judge = _FakeJudge()
        history = [
            {"role": "user", "content": "城市公共汽车管理规定是什么？"},
            {"role": "assistant", "content": "它是一份公交客运管理规章。"},
        ]

        with patch.object(evaluation_service, "LLMProvider", return_value=judge):
            result = evaluation_service.evaluate_qa(
                "它什么时候施行？",
                "该规定自 2017 年 5 月 1 日起施行。",
                [{"file_name": "规定.pdf", "score": 0.9, "text": "自 2017 年 5 月 1 日起施行"}],
                history=history,
            )

        self.assertIn("城市公共汽车管理规定是什么", judge.user_prompt)
        self.assertIn("它是一份公交客运管理规章", judge.user_prompt)
        self.assertEqual(result["faithfulness"], 0.9)


if __name__ == "__main__":
    unittest.main()
