import io
import json
import os
import tempfile
import unittest
import zipfile

from src.summarize import summarize_code
from app import app


class TestSummarizeCode(unittest.TestCase):
    def test_summarize_code_in_learning_format(self):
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
        with tempfile.TemporaryDirectory() as temp_dir:
            module_dir = os.path.join(temp_dir, "app")
            os.makedirs(module_dir, exist_ok=True)
            with open(os.path.join(module_dir, "math_utils.py"), "w", encoding="utf-8") as f:
                f.write("def add(a, b):\n    return a + b\n")
            with open(os.path.join(module_dir, "main.py"), "w", encoding="utf-8") as f:
                f.write("from app.math_utils import add\n\nprint(add(2, 3))\n")

            zip_path = os.path.join(temp_dir, "project.zip")
            with zipfile.ZipFile(zip_path, "w") as zf:
                for root, _, files in os.walk(module_dir):
                    for file_name in files:
                        file_path = os.path.join(root, file_name)
                        zf.write(file_path, os.path.relpath(file_path, temp_dir))

            client = app.test_client()
            with open(zip_path, "rb") as f:
                response = client.post(
                    "/summarize",
                    data={"project_file": (io.BytesIO(f.read()), "project.zip")},
                    content_type="multipart/form-data",
                )

            self.assertEqual(response.status_code, 200)
            payload = json.loads(response.data)
            self.assertIn("project_files", payload)
            self.assertTrue(any("math_utils.py" in item for item in payload["project_files"]))
            self.assertIn("Project overview", payload["summary"])
            self.assertIn("Architecture overview", payload["summary"])

    def test_project_tree_keeps_full_relative_paths_for_nested_files(self):
        with open(os.path.join("templates", "index.html"), "r", encoding="utf-8") as template_file:
            html = template_file.read()

        self.assertIn("current.files.push({ name: part, path: normalized })", html)
        self.assertIn("fileButton.dataset.filePath = fileEntry.path", html)


if __name__ == "__main__":
    unittest.main()