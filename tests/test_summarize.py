import unittest
from src.summarize import summarize_code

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

if __name__ == "__main__":
    unittest.main()