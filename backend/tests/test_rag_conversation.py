import unittest
from unittest.mock import patch

from services import rag_service


class _EmptyVectorStore:
    def count(self):
        return 0


class _FakeLLM:
    def __init__(self):
        self.received_history = None

    def generate(self, question, contexts, history=None):
        self.received_history = history
        return "这是连续对话的回答。"

    def model_name(self):
        return "fake-model"


class _PopulatedVectorStore:
    def count(self):
        return 1


class RagConversationTests(unittest.TestCase):
    def test_saved_history_is_passed_to_the_model(self):
        fake_llm = _FakeLLM()
        history = [
            {"role": "user", "content": "城市公共汽车管理规定是什么？"},
            {"role": "assistant", "content": "它是一份公交客运管理规章。"},
        ]

        with (
            patch.object(rag_service, "get_vector_store", return_value=_EmptyVectorStore()),
            patch.object(rag_service, "LLMProvider", return_value=fake_llm),
            patch.object(rag_service, "get_history", return_value=history),
            patch.object(rag_service, "append_turn", return_value=4),
            patch.object(
                rag_service,
                "detect_transit_intent",
                return_value={"intent": "unknown"},
            ),
        ):
            response = rag_service.ask_question(
                "它什么时候施行？",
                conversation_id="4e845a0d-cfc4-4cc6-88e1-6a13fe9af4b5",
            )

        self.assertEqual(fake_llm.received_history, history)
        self.assertEqual(response["conversation_id"], "4e845a0d-cfc4-4cc6-88e1-6a13fe9af4b5")
        self.assertEqual(response["history_message_count"], 4)

    def test_rag_evaluation_receives_conversation_history(self):
        fake_llm = _FakeLLM()
        history = [
            {"role": "user", "content": "城市公共汽车管理规定是什么？"},
            {"role": "assistant", "content": "它是一份公交客运管理规章。"},
        ]
        contexts = [{"file_name": "规定.pdf", "page": 1, "score": 0.9, "text": "规定内容"}]

        with (
            patch.object(rag_service, "get_vector_store", return_value=_PopulatedVectorStore()),
            patch.object(rag_service, "LLMProvider", return_value=fake_llm),
            patch.object(rag_service, "get_history", return_value=history),
            patch.object(rag_service, "append_turn", return_value=4),
            patch.object(rag_service, "detect_transit_intent", return_value={"intent": "unknown"}),
            patch.object(rag_service, "search", return_value=contexts),
            patch("services.evaluation_service.evaluate_qa", return_value={"faithfulness": 1.0}) as evaluate_qa,
        ):
            response = rag_service.ask_question(
                "它什么时候施行？",
                conversation_id="4e845a0d-cfc4-4cc6-88e1-6a13fe9af4b5",
            )

        evaluate_qa.assert_called_once_with(
            "它什么时候施行？",
            "这是连续对话的回答。",
            contexts,
            history=history,
        )
        self.assertEqual(response["evaluation"], {"faithfulness": 1.0})


if __name__ == "__main__":
    unittest.main()
