import io
from unittest.mock import patch
import unittest
import zipfile

from src.summarize import summarize_code
from app import app


class TestSummarizeCode(unittest.TestCase):
    @patch("src.summarize.get_groq_api_key", return_value=None)
    def test_summarize_code_in_learning_format(self, key):
        code_snippet = "def add(a, b):\n    return a + b\n\nprint(add(2, 3))"
        summary = summarize_code(code_snippet)
        required_sections = [
            "Project / Code Summary",
            "Key Components",
            "Pseudocode",
            "Step-by-Step Explanation",
            "Execution Flow",
            "Issues Detected",
            "Improved Code",
            "Learning Tip",
        ]
        for section in required_sections:
            self.assertIn(section, summary)

    def test_summarize_zip_project_upload(self):
        raw = io.BytesIO()
        with zipfile.ZipFile(raw, "w") as archive:
            archive.writestr("app/math_utils.py", "def add(a, b): return a + b")
            archive.writestr("other/math_utils.py", "print(2)")
        client = app.test_client()
        for route in ("/summarize", "/project"):
            response = client.post(route, data={"project_file": (io.BytesIO(raw.getvalue()), "project.zip")})
            self.assertEqual(response.status_code, 200)
            payload = response.get_json()
            self.assertEqual(payload["project_files"], ["app/math_utils.py", "other/math_utils.py"])
            if route == "/summarize":
                self.assertIn("Project overview", payload["summary"])
                self.assertIn("Architecture overview", payload["summary"])
        raw.seek(0)
        result = client.post("/project", data={"project_file": (raw, "project.zip"),
                                               "selected_file": "other/math_utils.py"})
        self.assertEqual(result.get_json()["code"], "print(2)")

    @patch("src.summarize.get_groq_api_key", return_value=None)
    def test_local_line_numbers(self, key):
        result = app.test_client().post("/explain", json={
            "code": "x = 1\n\nprint(x)", "question": "Why line 3?"})
        self.assertIn("Line 3", result.json["summary"])
        self.assertNotIn("Line 1", result.json["summary"])
        self.assertIn("Displays", result.json["summary"])

    @patch("src.summarize.get_groq_api_key", return_value="fake")
    @patch("src.summarize.call_groq_api", return_value="It displays x.")
    def test_follow_up(self, provider, key):
        result = app.test_client().post("/explain", json={
            "code": "x = 1\n"*4000 + "print(x)", "question": "Why line 4001?",
            "history": ["Tutor: x is a variable."]})
        self.assertEqual(result.json["summary"], "It displays x.")
        provider.assert_called_once()
        prompt = provider.call_args.args[0]
        self.assertIn("4001: print(x)", prompt)
        self.assertIn("Tutor: x is a variable.", prompt)

    def test_invalid_input(self):
        client = app.test_client()
        for code in (None, [], " ", "a"*200001):
            self.assertEqual(client.post("/explain", json={"code": code}).status_code, 400)
