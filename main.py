import sys
from src.parse_code import parse_code
from src.summarize import summarize_code

def main(file_path):
    tree = parse_code(file_path)
    code_snippet = " ".join(
        [node.text.decode("utf-8", errors="replace") for node in tree.root_node.children if node.text]
    )
    if not code_snippet.strip():
        code_snippet = tree.root_node.text.decode("utf-8", errors="replace")

    summary = summarize_code(code_snippet)
    print("Summary:")
    print(summary)

if __name__ == "__main__":
    if len(sys.argv) != 2:
        print("Usage: python main.py <file_path>")
    else:
        main(sys.argv[1])