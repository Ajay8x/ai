"""Regression tests for liked-answer persistence."""

import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from core.feedback_store import save_liked_answer


class TestFeedbackStore(unittest.TestCase):
    def test_liked_answer_is_saved_as_training_ready_jsonl(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            target = Path(temp_dir) / "liked_answers.jsonl"
            with patch("core.feedback_store.FEEDBACK_FILE", target):
                record = save_liked_answer(
                    "How do I greet in Python?",
                    "Use print('Hello').",
                    conversation_id="conv-test",
                    user_id="user-test",
                    intent="WRITE_CODE",
                )

            saved = json.loads(target.read_text(encoding="utf-8").strip())
            self.assertEqual(saved["id"], record["id"])
            self.assertEqual(saved["feedback"], "like")
            self.assertEqual(saved["intent"], "WRITE_CODE")
            self.assertEqual(saved["query"], "How do I greet in Python?")


if __name__ == "__main__":
    unittest.main()
