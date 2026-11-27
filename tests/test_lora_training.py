"""Regression checks for the optional CPU LoRA training workflow."""

import json
import os
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from training.finetune_lora_cpu import load_chat_records


class TestLoraTraining(unittest.TestCase):
    def test_jsonl_loader_accepts_common_instruction_response_fields(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            dataset_path = Path(temp_dir) / "chat.jsonl"
            dataset_path.write_text(
                "\n".join(
                    [
                        json.dumps({"prompt": "hello", "response": "namaste"}),
                        json.dumps({"instruction": "2+2", "output": "4"}),
                        json.dumps({"question": "capital", "answer": "Delhi"}),
                    ]
                ),
                encoding="utf-8",
            )

            records = load_chat_records(dataset_path)

        self.assertEqual(len(records), 3)
        self.assertIn("### Instruction:", records[0])
        self.assertIn("### Response:", records[0])
        self.assertIn("Delhi", records[2])

    def test_finetuning_readme_documents_cpu_lora_workflow(self):
        project_root = Path(__file__).resolve().parents[1]
        readme = (project_root / "data" / "finetune" / "README.md").read_text(encoding="utf-8")
        self.assertIn("chat_dataset.jsonl", readme)
        self.assertIn("RAG", readme)


if __name__ == "__main__":
    unittest.main()
