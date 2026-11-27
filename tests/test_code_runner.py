"""Regression tests for the bounded Python code runner."""

import unittest

from core.code_runner import run_python_code


class TestCodeRunner(unittest.TestCase):
    def test_runs_simple_python_and_returns_stdout(self):
        result = run_python_code("print('hello from runner')")
        self.assertTrue(result["success"])
        self.assertEqual(result["status"], "passed")
        self.assertIn("hello from runner", result["stdout"])

    def test_returns_runtime_error_instead_of_hiding_it(self):
        result = run_python_code("print(missing_variable)")
        self.assertFalse(result["success"])
        self.assertEqual(result["status"], "failed")
        self.assertIn("NameError", result["stderr"])

    def test_blocks_filesystem_and_process_operations(self):
        result = run_python_code("import subprocess\nsubprocess.run(['whoami'])")
        self.assertFalse(result["success"])
        self.assertEqual(result["status"], "blocked")

    def test_timeout_is_reported(self):
        result = run_python_code("while True: pass", timeout_seconds=1)
        self.assertFalse(result["success"])
        self.assertEqual(result["status"], "timeout")


if __name__ == "__main__":
    unittest.main()
