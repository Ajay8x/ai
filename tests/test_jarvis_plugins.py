"""Regression tests for Jarvis plugins, styled/Hindi PDF generation, Reply-ID resolution, and Hinglish routing."""

import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from ai.neural.intent_classifier import intent_classifier
from core.router import _maybe_auto_create_document
from plugins.doc_creator.doc_creator_plugin import CreateDocumentTool
from plugins.sandbox_python.sandbox_plugin import RunSandboxedPythonTool


class TestJarvisPluginsAndRouting(unittest.TestCase):
    def test_styled_hindi_pdf_creation_and_cleanup(self):
        tool = CreateDocumentTool()
        body = (
            "# Summary\n"
            "**AJAX AI** supports *styled* PDFs.\n\n"
            "## हिंदी सपोर्ट\n"
            "नमस्ते! यह एक परीक्षण PDF है।\n\n"
            "| Item | Status |\n|---|---|\n| PDF | Ready |\n"
        )
        res = tool.execute("pdf", "Pytest Styled PDF", body, "pytest_styled_hindi.pdf")
        self.assertTrue(res.success, msg=res.error)
        out_path = res.metadata["path"]
        try:
            self.assertTrue(os.path.exists(out_path))
            self.assertGreater(os.path.getsize(out_path), 1000)
        finally:
            if os.path.exists(out_path):
                os.remove(out_path)

    def test_reply_id_resolution_in_auto_pdf(self):
        ref_code = "# Java Bank Account\n```java\npublic class BankAccount {}\n```"
        res = _maybe_auto_create_document(
            "rep_wqoofv_mxdnzecs isi ka pdf banao",
            referenced_id="rep_wqoofv_mxdnzecs",
            referenced_content=ref_code,
        )
        self.assertIsNotNone(res)
        self.assertIn("Java_Bank_Account", res["filename"])
        out_path = res["tool_result"]["metadata"]["path"]
        if os.path.exists(out_path):
            os.remove(out_path)

    def test_sandbox_python_blocks_input_and_runs_math(self):
        tool = RunSandboxedPythonTool()
        blocked = tool.execute("x = input('name: ')")
        self.assertFalse(blocked.success)
        self.assertIn("security policy", (blocked.error or "").lower())

        ok = tool.execute("print(sum([10, 20, 30]))")
        self.assertTrue(ok.success, msg=ok.error)
        self.assertIn("60", ok.output or "")

    def test_hinglish_plugin_intents_predict_tools(self):
        cases = {
            "mera ip dikhao": ("IP_ADDRESS", "get_ip_address"),
            "aaj ka briefing do": ("STARTUP_BRIEFING", "get_startup_briefing"),
            "pc health check karo": ("HEARTBEAT_CHECK", "heartbeat_check"),
            "calendar events dikhao": ("LIST_CALENDAR", "list_calendar_events"),
            "clipboard padho": ("READ_CLIPBOARD", "read_clipboard"),
            "screen par kya likha hai": ("SCREEN_OCR", "read_screen_ocr"),
            "volume kam karo": ("VOLUME_CONTROL", "control_volume"),
            "data backup banao": ("ENCRYPTED_BACKUP", "export_encrypted_backup"),
            "mere notes dikhao": ("READ_NOTES", "read_quick_notes"),
            "kal ka mausam kaisa rahega": ("WEATHER_FORECAST", "get_weather_forecast"),
        }
        for query, (exp_intent, exp_tool) in cases.items():
            with self.subTest(query=query):
                pred = intent_classifier.predict(query)
                self.assertEqual(pred["intent"], exp_intent)
                self.assertEqual(pred["tool"], exp_tool)


if __name__ == "__main__":
    unittest.main()
