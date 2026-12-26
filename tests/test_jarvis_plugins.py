"""Regression tests for Jarvis plugins, styled/Hindi PDF generation, Reply-ID resolution, and Hinglish routing."""

import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from ai.neural.intent_classifier import intent_classifier
from core.router import _maybe_auto_create_document, _maybe_navigate_internal_page
from database.crud import create_conversation, get_conversation, update_conversation, delete_conversation
from controllers.code_controller import list_workspace_files, read_workspace_file, save_workspace_file, create_workspace_entry, delete_workspace_file, run_local_terminal_command
from controllers.system_controller import get_system_connectivity, get_proactive_alerts
from plugins.advanced_tools.advanced_tools_plugin import (
    CreateZipArchiveTool,
    ListZipArchiveTool,
    FindDuplicateFilesTool,
)
from plugins.doc_creator.doc_creator_plugin import (
    CreateDocumentTool,
    MergePDFsTool,
    SplitPDFTool,
    WatermarkPDFTool,
)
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

    def test_pdf_merge_split_and_watermark(self):
        creator = CreateDocumentTool()
        p1 = creator.execute("pdf", "Doc One", "Page one content", "pytest_m1.pdf").metadata["path"]
        p2 = creator.execute("pdf", "Doc Two", "Page two content", "pytest_m2.pdf").metadata["path"]
        created_files = [p1, p2]
        try:
            merged = MergePDFsTool().execute([p1, p2], "pytest_merged.pdf")
            self.assertTrue(merged.success, msg=merged.error)
            self.assertEqual(merged.metadata["pages"], 2)
            created_files.append(merged.metadata["path"])

            split_res = SplitPDFTool().execute(merged.metadata["path"], "2", "pytest_split.pdf")
            self.assertTrue(split_res.success, msg=split_res.error)
            self.assertEqual(split_res.metadata["pages"], 1)
            created_files.append(split_res.metadata["path"])

            wm_res = WatermarkPDFTool().execute(split_res.metadata["path"], "CONFIDENTIAL", "pytest_wm.pdf")
            self.assertTrue(wm_res.success, msg=wm_res.error)
            self.assertEqual(wm_res.metadata["pages"], 1)
            created_files.append(wm_res.metadata["path"])
        finally:
            for f in created_files:
                if f and os.path.exists(f):
                    os.remove(f)

    def test_conversation_rename_and_pin(self):
        cid = create_conversation("Temp Chat", user_id="pytest-user")
        try:
            ok = update_conversation(cid, title="Pinned AI Notes", is_pinned=True, user_id="pytest-user")
            self.assertTrue(ok)
            conv = get_conversation(cid, user_id="pytest-user")
            self.assertEqual(conv["title"], "Pinned AI Notes")
            self.assertEqual(int(conv["is_pinned"]), 1)
        finally:
            delete_conversation(cid, user_id="pytest-user")

    def test_zip_and_duplicate_finder_tools(self):
        import asyncio
        import tempfile
        with tempfile.TemporaryDirectory() as tmpdir:
            f1 = os.path.join(tmpdir, "a.txt")
            f2 = os.path.join(tmpdir, "b.txt")
            with open(f1, "w", encoding="utf-8") as fp:
                fp.write("identical content")
            with open(f2, "w", encoding="utf-8") as fp:
                fp.write("identical content")

            dup_res = FindDuplicateFilesTool().execute(tmpdir)
            self.assertTrue(dup_res.success)
            self.assertEqual(dup_res.metadata["duplicate_groups"], 1)

            zip_res = CreateZipArchiveTool().execute([f1, f2], "pytest_archive.zip")
            self.assertTrue(zip_res.success, msg=zip_res.error)
            zpath = zip_res.metadata["path"]
            try:
                list_res = ListZipArchiveTool().execute(zpath)
                self.assertTrue(list_res.success)
                self.assertEqual(list_res.metadata["count"], 2)
            finally:
                if os.path.exists(zpath):
                    os.remove(zpath)

        conn = asyncio.run(get_system_connectivity({"id": "pytest-user", "role": "user"}))
        self.assertIn("recommended_mode", conn)
        alerts = asyncio.run(get_proactive_alerts({"id": "pytest-user", "role": "user"}))
        self.assertIn("alerts", alerts)

    def test_coder_workspace_tree_and_security(self):
        import asyncio
        import tempfile
        from fastapi import HTTPException

        # Empty root must never expose server files
        empty_tree = asyncio.run(list_workspace_files({"id": "pytest-user", "role": "user"}))
        self.assertEqual(empty_tree["files"], [])

        # Server root & .env must be strictly blocked
        with self.assertRaises(HTTPException):
            asyncio.run(read_workspace_file("main.py", root="", _current_user={"id": "pytest-user", "role": "user"}))
        with self.assertRaises(HTTPException):
            asyncio.run(read_workspace_file(".env", root="", _current_user={"id": "pytest-user", "role": "user"}))

        # User PC folder outside server root works safely
        with tempfile.TemporaryDirectory() as user_dir:
            sample = os.path.join(user_dir, "hello.py")
            with open(sample, "w", encoding="utf-8") as fp:
                fp.write("print('user folder ok')")
            tree = asyncio.run(list_workspace_files({"id": "pytest-user", "role": "user"}, root=user_dir))
            self.assertIn("hello.py", tree["files"])
            f_data = asyncio.run(read_workspace_file("hello.py", root=user_dir, _current_user={"id": "pytest-user", "role": "user"}))
            self.assertIn("user folder ok", f_data["content"])

            ps_res = asyncio.run(run_local_terminal_command({"command": "Write-Output 'ps_ok'", "shell": "powershell", "root": user_dir}, _current_user={"id": "pytest-user", "role": "user"}))
            self.assertTrue(ps_res["success"])
            self.assertIn("ps_ok", ps_res["stdout"])

            cmd_res = asyncio.run(run_local_terminal_command({"command": "echo cmd_ok", "shell": "cmd", "root": user_dir}, _current_user={"id": "pytest-user", "role": "user"}))
            self.assertTrue(cmd_res["success"])
            self.assertIn("cmd_ok", cmd_res["stdout"])

            with self.assertRaises(HTTPException):
                asyncio.run(run_local_terminal_command({"command": "type .env", "shell": "cmd", "root": user_dir}, _current_user={"id": "pytest-user", "role": "user"}))

            save_res = asyncio.run(save_workspace_file({"path": "hello.py", "root": user_dir, "content": "print('saved!')"}, _current_user={"id": "pytest-user", "role": "user"}))
            self.assertTrue(save_res["success"])
            with open(sample, "r", encoding="utf-8") as fp:
                self.assertEqual(fp.read(), "print('saved!')")

            with self.assertRaises(HTTPException):
                asyncio.run(save_workspace_file({"path": ".env", "root": user_dir, "content": "BAD=1"}, _current_user={"id": "pytest-user", "role": "user"}))

            mk_dir = asyncio.run(create_workspace_entry({"path": "subpkg", "root": user_dir, "kind": "folder"}, _current_user={"id": "pytest-user", "role": "user"}))
            self.assertTrue(mk_dir["success"])
            self.assertTrue(os.path.isdir(os.path.join(user_dir, "subpkg")))

            mk_file = asyncio.run(create_workspace_entry({"path": "subpkg/app.py", "root": user_dir, "kind": "file"}, _current_user={"id": "pytest-user", "role": "user"}))
            self.assertTrue(mk_file["success"])
            self.assertTrue(os.path.isfile(os.path.join(user_dir, "subpkg", "app.py")))

            del_res = asyncio.run(delete_workspace_file({"path": "subpkg/app.py", "root": user_dir}, _current_user={"id": "pytest-user", "role": "user"}))
            self.assertTrue(del_res["success"])
            self.assertFalse(os.path.isfile(os.path.join(user_dir, "subpkg", "app.py")))

            with self.assertRaises(HTTPException):
                asyncio.run(delete_workspace_file({"path": ".env", "root": user_dir}, _current_user={"id": "pytest-user", "role": "user"}))

    def test_open_internal_page_navigation(self):
        for q, expected_url in [
            ("open ide", "/AJAX/coder"),
            ("open chat", "/AJAX/chat"),
            ("dashboard kholo", "/AJAX/dashboard"),
            ("open documents", "/AJAX/documents"),
            ("open memory", "/AJAX/memory"),
            ("open brain", "/AJAX/brain"),
            ("open intents", "/AJAX/intents"),
            ("open system", "/AJAX/system"),
            ("open settings", "/AJAX/settings"),
            ("open admin", "/AJAX/admin"),
        ]:
            with self.subTest(q=q):
                nav = _maybe_navigate_internal_page(q)
                self.assertIsNotNone(nav)
                self.assertEqual(nav["url"], expected_url)


if __name__ == "__main__":
    unittest.main()
