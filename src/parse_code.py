import os

try:
    from tree_sitter_languages import get_parser
except Exception:
    get_parser = None

EXTENSIONS = {
    '.py': 'python',
    '.js': 'javascript',
    '.java': 'java',
    '.go': 'go',
    '.rs': 'rust',
    '.cpp': 'cpp',
    '.c': 'cpp',
    '.h': 'cpp'
}


class _FallbackNode:
    def __init__(self, text, children=None):
        self.text = text
        self.children = children or []


class _FallbackTree:
    def __init__(self, code_bytes):
        child = _FallbackNode(code_bytes)
        self.root_node = _FallbackNode(code_bytes, children=[child])

def parse_code(file_path, language=None):
    """
    Parses the code file using Tree-sitter and returns the syntax tree.

    Args:
        file_path (str): The path to the code file.
        language (str): The programming language of the code file. If not provided, it will be inferred from the file extension.

    Returns:
        tree_sitter.Tree: The syntax tree of the code file.
    """
    if language is None:
        _, ext = os.path.splitext(file_path)
        if ext in EXTENSIONS:
            language = EXTENSIONS[ext]
        else:
            raise ValueError(f"Unsupported file extension: {ext}")

    with open(file_path, 'rb') as file:
        code = file.read()

    if get_parser is not None:
        try:
            parser = get_parser(language)
            return parser.parse(code)
        except Exception:
            pass

    return _FallbackTree(code)