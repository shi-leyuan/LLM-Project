import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from services import conversation_service


class ConversationServiceTests(unittest.TestCase):
    def test_persists_and_reads_recent_turns(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            store_path = Path(temp_dir) / "conversations.json"
            with patch.object(conversation_service, "CONVERSATIONS_PATH", store_path):
                conversation_id = conversation_service.create_conversation_id()
                conversation_service.append_turn(
                    conversation_id,
                    "管理规定什么时候施行？",
                    "该规定自 2017 年 5 月 1 日起施行。",
                )

                history = conversation_service.get_history(conversation_id)

        self.assertEqual(len(history), 2)
        self.assertEqual(history[0]["role"], "user")
        self.assertIn("2017", history[1]["content"])

    def test_short_follow_up_uses_previous_question_for_retrieval(self):
        query = conversation_service.build_retrieval_query(
            "它适用于哪些范围？",
            [{"role": "user", "content": "城市公共汽车管理规定是什么？"}],
        )

        self.assertIn("城市公共汽车管理规定", query)
        self.assertIn("它适用于哪些范围", query)


if __name__ == "__main__":
    unittest.main()
