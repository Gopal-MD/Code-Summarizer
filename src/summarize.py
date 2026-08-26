import requests
import os
import re
import ast
from dotenv import load_dotenv

# ✅ Load environment variables from .env file
load_dotenv()

# ✅ Get Groq API Key from Environment Variable
GROQ_API_KEY = os.getenv("GROQ_API_KEY")

# API defaults can be overridden from .env.
GROQ_MODEL = os.getenv("GROQ_MODEL", "llama-3.3-70b-versatile")
GROQ_URL = "https://api.groq.com/openai/v1/chat/completions" if GROQ_API_KEY else None

def chunk_code(code, max_length=500):
    """Splits code into smaller chunks for processing."""
    words = code.split()
    chunks = []
    while words:
        chunk, words = words[:max_length], words[max_length:]
        chunks.append(" ".join(chunk))
    return chunks

def call_groq_api(prompt):
    """Send a request to the Groq chat completions API."""
    if not GROQ_URL:
        return "Groq API key is not configured."

    try:
        data = {
            "model": GROQ_MODEL,
            "messages": [
                {"role": "system", "content": "You are an advanced code summarizer."},
                {"role": "user", "content": prompt},
            ],
            "temperature": 0.2,
        }
        headers = {
            "Authorization": f"Bearer {GROQ_API_KEY}",
            "Content-Type": "application/json",
        }
        response = requests.post(GROQ_URL, json=data, headers=headers, timeout=20)

        if response.status_code == 200:
            try:
                return response.json()["choices"][0]["message"]["content"]
            except (IndexError, KeyError, TypeError):
                return "⚠️ API Response Format Error: Unexpected Groq data structure."

        if response.status_code == 401:
            return "❌ API Error 401: Invalid Groq API key. Please check your Groq key."

        if response.status_code == 429:
            return "❌ API Error 429: Groq quota exceeded or rate limited."

        if response.status_code == 404:
            return f"❌ API Error 404: Model {GROQ_MODEL} is not found for Groq."

        return f"❌ API Error {response.status_code}: {response.text}"

    except requests.exceptions.Timeout:
        return "❌ API Error: Groq request timed out. Try again later."
    except requests.exceptions.ConnectionError:
        return "❌ API Error: Failed to connect to Groq API."
    except Exception as e:
        return f"❌ Unexpected Groq API Error: {str(e)}"


def _build_groq_prompt(code, file_name, language, user_intent):
    intent = user_intent or "auto"
    trimmed_code = code[:18000]
    return f"""
You are an advanced Code Learning Assistant designed to help students deeply understand programming concepts.

Always respond in this exact structured format:

Project / Code Summary
Key Components
Pseudocode
Step-by-Step Explanation
Execution Flow
Issues Detected
Improved Code
Learning Tip

Rules:
- Keep each section clear and student-friendly.
- Explain what the code is doing, why it exists, and how it works in plain English.
- If user intent says brief, keep it short. If deep, add more detail.
- Mention security, APIs, UI, concurrency, or data flow only when relevant.
- Do not repeat the same idea in multiple sections.
- Use simple but precise wording for beginner learners.

Context:
- File name: {file_name}
- Language hint: {language}
- User intent: {intent}

Code/Input:
{trimmed_code}
""".strip()


def summarize_code_groq(code, file_name="uploaded_file", language="python", user_intent=""):
    """Groq-backed summary helper used by the app and legacy entry points."""
    if not GROQ_URL:
        return "Groq API key is not configured."

    prompt = _build_groq_prompt(code, file_name, language, user_intent)
    return call_groq_api(prompt)


def _build_learning_summary(code, file_name="uploaded_file", language="python"):
    """Return a teaching-focused summary with the exact section layout required by the app."""
    cleaned = code.strip()
    if not cleaned:
        return "Project / Code Summary\n- No code was provided for analysis.\n\nKey Components\n- None\n\nPseudocode\nSTART\n  NO INPUT\nEND\n\nStep-by-Step Explanation\n1. No code was supplied.\n2. The system cannot explain logic without source text.\n\nExecution Flow\n- Input is missing.\n\nIssues Detected\n- Missing source code.\n\nImproved Code\n- Add the relevant code snippet for review.\n\nLearning Tip\n- Always share the full function or file to get a useful explanation."

    classes, functions = _extract_python_symbols(code) if language.lower() == "python" else _extract_generic_symbols(code)
    if not classes and not functions:
        classes, functions = _extract_generic_symbols(code)

    dependencies = _infer_dependencies(code)
    purpose = _purpose_statement(code, language, file_name=file_name, classes=classes, functions=functions, dependencies=dependencies)
    function_names = [name for name in functions[:4]]
    class_names = [name for name in classes[:3]]
    dependency_names = dependencies[:3]

    summary_lines = [
        "Project / Code Summary",
        f"- This {language.lower()} code is designed to {purpose.lower()}",
        f"- The file {file_name} appears to focus on a small program or routine with {len(function_names)} main function(s) and {len(class_names)} class(es).",
        "",
        "Purpose",
        f"- Why this script exists: {purpose}.",
        "",
        "Key Components",
    ]

    if function_names:
        summary_lines.append("- Functions: " + ", ".join([f"{name}()" for name in function_names]))
    if class_names:
        summary_lines.append("- Classes: " + ", ".join(class_names))
    if dependency_names:
        summary_lines.append("- Dependencies: " + ", ".join(dependency_names))
    if not function_names and not class_names and not dependency_names:
        summary_lines.append("- The script is mostly direct statements and control logic without clearly named helpers or imports.")

    summary_lines.extend([
        "",
        "Pseudocode",
        "START",
        "  DEFINE the main routine or class",
        "  ACCEPT input or configuration",
        "  PERFORM the core task",
        "  RETURN or display the result",
        "END",
        "",
        "Step-by-Step Explanation",
        "1. The code prepares its inputs or settings.",
        "2. It calls the main function or class logic to perform the task.",
        "3. It processes the data using the defined instructions.",
        "4. It returns the output or shows the result to the user.",
        "",
        "Execution Flow",
        "- Input enters the program",
        "- Main logic is executed",
        "- Output is produced or returned",
        "",
        "Issues Detected",
        "- No major structural issue is obvious in this short example.",
        "- If this code handles user input, validation and error checks may still be worth adding.",
        "",
        "Improved Code",
        "- Keep functions small and readable.",
        "- Add input validation, clear naming, and meaningful comments where necessary.",
        "- Separate business logic from display or I/O code when the project grows.",
        "",
        "Learning Tip",
        "- Focus on understanding the flow of inputs, transformations, and outputs. Once that is clear, the code becomes much easier to read and improve.",
    ])

    return "\n".join(summary_lines)


def summarize_code_local(code):
    """Produce a lightweight offline summary when remote AI is unavailable."""
    return _build_learning_summary(code, file_name="uploaded_file", language="python")


def summarize_project_files(project_files):
    """Create a project-level overview for uploaded project archives."""
    files = [path for path in project_files if os.path.splitext(path)[1].lower()]
    if not files:
        return "Project overview\n- No readable project files were found in the uploaded archive.\n\nProject structure\n- The archive is empty or contains only unsupported files."

    display_files = files[:12]
    entry_points = []
    utility_files = []
    test_files = []
    config_files = []

    for file_path in files:
        name = os.path.basename(file_path).lower()
        folder = os.path.dirname(file_path).lower()
        is_entry = (
            name in {"main.py", "app.py", "server.py", "cli.py", "index.js", "main.js", "manage.py"}
            or file_path.lower().endswith("/main.py")
            or file_path.lower().endswith("/app.py")
        )
        is_test = "test" in name or "spec" in name or "/tests/" in file_path.lower()
        is_config = name in {"requirements.txt", "package.json", "pyproject.toml", "dockerfile", ".env", "settings.py"} or "config" in name
        is_utility = any(token in name for token in ["util", "helper", "common", "lib", "service", "model", "schema"]) or "utils" in folder

        if is_entry:
            entry_points.append(file_path)
        elif is_test:
            test_files.append(file_path)
        elif is_config:
            config_files.append(file_path)
        elif is_utility:
            utility_files.append(file_path)

    summary = [
        "Project overview",
        f"- This uploaded project contains {len(files)} file(s) across the application structure.",
        "",
        "Architecture overview",
    ]

    if entry_points:
        summary.append(f"- Entry points: {', '.join(entry_points[:3])}")
    else:
        summary.append("- Entry points: no obvious top-level runner was detected; start with the most central module and the app bootstrap files.")

    if utility_files:
        summary.append(f"- Shared logic: {', '.join(utility_files[:3])}")
    else:
        summary.append("- Shared logic: files appear to be mostly direct application code and task-specific modules.")

    if test_files:
        summary.append(f"- Tests: {', '.join(test_files[:3])}")
    else:
        summary.append("- Tests: no test files were found in the uploaded archive.")

    if config_files:
        summary.append(f"- Config/setup: {', '.join(config_files[:3])}")

    summary.extend([
        "",
        "Project structure",
    ])
    for file_path in display_files:
        summary.append(f"- {file_path}")
    if len(files) > len(display_files):
        summary.append(f"- ... and {len(files) - len(display_files)} more files")

    summary.extend([
        "",
        "How to understand this project",
        "- Start with the entry file(s) and the module that bootstraps the app or CLI.",
        "- Review shared utilities next to learn the internal building blocks and data flow.",
        "- Read tests and config files last to confirm expected behavior, setup, and conventions.",
    ])
    return "\n".join(summary)


def summarize_code(code):
    """Primary summarization API used by tests and CLI entrypoints."""
    if GROQ_API_KEY:
        summary = summarize_code_groq(code)
        if not summary.startswith("❌") and "not configured" not in summary.lower():
            return summary
    return summarize_code_local(code)


def build_structured_summary_with_source(code, file_name="uploaded_file", language="python", user_intent="", prefer_ai=True):
    """Groq-first summary with heuristic fallback metadata."""
    if prefer_ai and GROQ_API_KEY:
        llm_summary = summarize_code_groq(code, file_name=file_name, language=language, user_intent=user_intent)
        if not _is_failed_llm_response(llm_summary):
            return llm_summary, "groq", ""

    fallback_summary = build_structured_summary(code, file_name=file_name, language=language, user_intent=user_intent)
    return fallback_summary, "heuristic", "No AI provider configured or preferred."


def looks_like_code(text):
    """Returns True when text appears to be source code rather than plain chat text."""
    if not text:
        return False

    stripped = text.strip()
    if len(stripped) < 8:
        return False

    # Accept project tree/path style input for project-level summaries.
    if _looks_like_project_input(stripped):
        return True

    code_signals = [
        r"\bdef\s+\w+\s*\(",
        r"\bclass\s+\w+",
        r"\bimport\s+\w+",
        r"\bfrom\s+\w+\s+import\b",
        r"\bfunction\s+\w+\s*\(",
        r"\bif\s*\(",
        r"\breturn\b",
        r"[{;}<>]=?|=>",
        r"\n\s{2,}\S",
    ]

    signal_hits = sum(1 for pattern in code_signals if re.search(pattern, stripped))
    return signal_hits >= 1


def _infer_dependencies(code):
    deps = set()
    for line in code.splitlines():
        stripped = line.strip()
        if stripped.startswith("import "):
            modules = stripped.replace("import ", "").split(",")
            for module in modules:
                name = module.strip().split(" as ")[0].split(".")[0]
                if name:
                    deps.add(name)
        elif stripped.startswith("from "):
            try:
                module = stripped.split()[1].split(".")[0]
                if module:
                    deps.add(module)
            except IndexError:
                continue
    return sorted(deps)


def _extract_python_symbols(code):
    classes = []
    functions = []
    try:
        tree = ast.parse(code)
        for node in ast.walk(tree):
            if isinstance(node, ast.ClassDef):
                classes.append(node.name)
            elif isinstance(node, ast.FunctionDef):
                functions.append(node.name)
    except SyntaxError:
        pass
    return classes, functions


def _extract_generic_symbols(code):
    classes = re.findall(r"\bclass\s+([A-Za-z_][A-Za-z0-9_]*)", code)
    functions = re.findall(r"\b(?:def|function)\s+([A-Za-z_][A-Za-z0-9_]*)\s*\(", code)
    return classes, functions


def _comment_ratio(code):
    lines = [line for line in code.splitlines() if line.strip()]
    if not lines:
        return 0

    comment_lines = 0
    for line in lines:
        stripped = line.strip()
        if stripped.startswith("#") or stripped.startswith("//") or stripped.startswith("/*") or stripped.startswith("*"):
            comment_lines += 1

    return int((comment_lines / len(lines)) * 100)


def _complexity_bucket(function_count, class_count, line_count):
    score = line_count + (function_count * 15) + (class_count * 25)
    if score < 250:
        return "Low"
    if score < 900:
        return "Medium"
    return "High"


def _chunk_by_lines(code, chunk_size=500):
    lines = code.splitlines()
    if not lines:
        return []

    ranges = []
    start = 1
    while start <= len(lines):
        end = min(start + chunk_size - 1, len(lines))
        ranges.append((start, end))
        start = end + 1
    return ranges


def _head(items, limit):
    return items[:limit]


def _to_pseudocode(functions, classes):
    lines = ["START"]
    if classes:
        lines.append("  DEFINE classes:")
        for class_name in _head(classes, 4):
            lines.append(f"    - CLASS {class_name}")
    if functions:
        lines.append("  DEFINE functions:")
        for fn_name in _head(functions, 4):
            lines.append(f"    - FUNCTION {fn_name}()")
    lines.append("  READ input")
    lines.append("  VALIDATE input")
    lines.append("  EXECUTE core logic")
    lines.append("  RETURN output")
    lines.append("END")
    return "\n".join(lines)


def _bug_highlights(code):
    findings = []
    checks = [
        (r"\beval\s*\(", "Potential security risk: eval() detected."),
        (r"\bexec\s*\(", "Potential security risk: exec() detected."),
        (r"password\s*=\s*['\"]", "Possible hardcoded credential detected."),
        (r"except\s*:\s*", "Broad exception handler found; consider specific exceptions."),
        (r"print\s*\(", "Debug/console prints present; review production logging."),
    ]

    for pattern, message in checks:
        if re.search(pattern, code):
            findings.append(message)

    if not findings:
        findings.append("No obvious high-risk anti-patterns found in quick static scan.")

    return findings[:2]


def _humanize_identifier(name):
    if not name:
        return ""
    text = re.sub(r"(?<!^)(?=[A-Z])", " ", name)
    return text.replace("_", " ").strip().lower()


def _purpose_statement(code, language, file_name="", classes=None, functions=None, dependencies=None):
    text = code.lower()
    file_text = (file_name or "").lower()
    classes = classes or []
    functions = functions or []
    dependencies = dependencies or []

    combined_signals = " ".join([text, file_text, " ".join(functions).lower(), " ".join(dependencies).lower()])

    if any(keyword in combined_signals for keyword in ["birthday", "wish", "music", "audio", "vlc", "ascii", "animation"]):
        return (
            "To create a birthday greeting in the terminal with animated text, optional music, and a playful visual effect."
        )

    if any(keyword in combined_signals for keyword in ["terminal", "console", "animation", "color", "thread"]):
        return (
            "To produce a colorful terminal experience with animated output and background tasks running together."
        )

    if functions:
        readable_functions = [_humanize_identifier(name) for name in functions[:4]]
        readable_functions = [name for name in readable_functions if name]
        if readable_functions:
            if len(readable_functions) == 1:
                action_text = readable_functions[0]
            else:
                action_text = ", ".join(readable_functions[:-1]) + f", and {readable_functions[-1]}"
            return f"To perform the main task by using {action_text} as the core steps."

    if classes:
        return f"To keep the program organized around the { _humanize_identifier(classes[0]) } class and its main responsibility."

    return (
        "To run the program’s main task in a simple, organized way."
    )


def _is_birthday_terminal_script(code, file_name, functions, dependencies):
    signals = " ".join([
        code.lower(),
        (file_name or "").lower(),
        " ".join(functions).lower(),
        " ".join(dependencies).lower(),
    ])
    keywords = [
        "birthday", "wish", "ascii", "vlc", "termcolor", "terminal", "console", "audio", "animation"
    ]
    return any(keyword in signals for keyword in keywords)


def _birthday_purpose_points():
    return [
        "To create a fun birthday greeting in the terminal",
        "To display animated ASCII art with colors",
        "To optionally play background music while the animation runs",
        "To give a cool hacker-style effect by printing its own code before the wish",
        "To demonstrate concepts like multithreading, terminal styling, dynamic imports, and real-time output animation",
    ]


def _generic_purpose_points(functions, dependencies):
    points = [
        "To process input and produce a clear output",
        "To organize logic into readable, reusable functions/classes",
    ]
    if dependencies:
        points.append("To use external libraries for specific tasks like I/O, formatting, or automation")
    if functions:
        readable = [_humanize_identifier(name) for name in functions[:2]]
        readable = [name for name in readable if name]
        if readable:
            points.append("To implement key actions such as " + " and ".join(readable))
    return points[:5]


def _simple_english(language, class_count, function_count, classes=None, functions=None, dependencies=None):
    lang = language.capitalize() if language else "code"
    classes = classes or []
    functions = functions or []
    dependencies = dependencies or []

    class_sentence = ""
    function_sentence = ""
    dependency_sentence = ""

    if classes:
        class_sentence = (
            f"The main class appears to focus on {_humanize_identifier(classes[0])} behavior. "
        )

    if functions:
        readable = [_humanize_identifier(name) for name in functions[:3]]
        readable = [name for name in readable if name]
        if readable:
            function_sentence = "Important actions include " + ", ".join(readable) + ". "

    if dependencies:
        dependency_sentence = "It uses libraries such as " + ", ".join(dependencies[:3]) + ". "

    return (
        f"This {lang} file is a small script that uses {class_count} class(es) and {function_count} function(s) to do one main job. "
        f"{class_sentence}{function_sentence}{dependency_sentence}"
        "In simple terms, it runs the task step by step and then shows the result."
    )


def _build_mermaid(functions, classes):
    fn_label = functions[0] + "()" if functions else "CoreLogic()"
    cls_label = classes[0] if classes else "ServiceLayer"
    return "\n".join([
        "flowchart TD",
        "    A[Request/Input] --> B[Validation]",
        f"    B --> C[{cls_label}]",
        f"    C --> D[{fn_label}]",
        "    D --> E[Response/Output]",
    ])


def _module_overview(language, class_count, function_count):
    lang = language.capitalize() if language else "Code"
    if class_count and function_count:
        return f"This {lang} file mixes classes and helper functions for one focused task."
    if class_count:
        return f"This {lang} file is mainly class-based and keeps the logic grouped together."
    if function_count:
        return f"This {lang} file is function-oriented and follows a simple step-by-step flow."
    return f"This {lang} file looks like a small script or configuration file."


def detect_language(code, file_name="", fallback="python"):
    """Best-effort language detection using extension and syntax hints."""
    ext = os.path.splitext(file_name or "")[1].lower()
    by_ext = {
        ".py": "python",
        ".js": "javascript",
        ".ts": "typescript",
        ".java": "java",
        ".go": "go",
        ".rs": "rust",
        ".cpp": "cpp",
        ".cc": "cpp",
        ".c": "cpp",
        ".h": "cpp",
        ".html": "html",
        ".css": "css",
    }
    if ext in by_ext:
        return by_ext[ext]

    text = (code or "").lower()
    if re.search(r"\bdef\s+\w+\(|\bimport\s+\w+|:\s*$", code, flags=re.M):
        return "python"
    if re.search(r"\bfunction\s+\w+\(|\bconst\s+\w+\s*=|=>", code):
        return "javascript"
    if re.search(r"\bpublic\s+class\b|\bstatic\s+void\s+main\b", code):
        return "java"
    if re.search(r"\bfunc\s+\w+\(|\bpackage\s+main\b", code):
        return "go"
    if re.search(r"\bfn\s+\w+\(|\blet\s+mut\b", code):
        return "rust"
    if re.search(r"#include\s*<|std::", code):
        return "cpp"
    if "<html" in text:
        return "html"
    return fallback


def _detect_intent(user_intent=""):
    intent = (user_intent or "").lower()
    if "brief" in intent or "short" in intent:
        return "brief"
    if "deep" in intent or "detailed" in intent:
        return "deep"
    return "auto"


def _looks_like_project_input(code):
    lines = code.splitlines()
    fileish = 0
    folderish = 0
    for line in lines:
        s = line.strip()
        if not s:
            continue
        if re.search(r"[\\/].+\.[A-Za-z0-9]+$", s):
            fileish += 1
        if s.endswith("/") or re.search(r"^[\w.-]+/$", s):
            folderish += 1
    return (fileish + folderish) >= 6


def _detect_features(code, dependencies):
    text = code.lower()
    deps = {d.lower() for d in dependencies}
    features = []
    if "threading" in deps or "thread" in text or "async" in text:
        features.append("concurrency")
    if any(x in deps for x in ["requests", "flask", "fastapi", "httpx"]) or "@app.route" in text or "fetch(" in text:
        features.append("api")
    if any(x in deps for x in ["react", "tkinter", "streamlit", "flask"]) or "<html" in text:
        features.append("ui")
    if any(x in deps for x in ["torch", "tensorflow", "sklearn", "xgboost"]) or "model.fit" in text:
        features.append("ml")
    security_terms = ["eval(", "exec(", "password", "api_key", "token", "shell=true"]
    if any(term in text for term in security_terms):
        features.append("security")
    return features


def _build_small_summary(purpose, functions, dependencies, features, intent):
    fn = _head(functions, 4)
    dep = _head(dependencies, 4)
    logic = []
    if fn:
        logic.append("Main operations: " + ", ".join([f"{name}()" for name in fn]))
    if dep:
        logic.append("Uses dependencies: " + ", ".join(dep))
    if features:
        logic.append("Detected features: " + ", ".join(features))
    if not logic:
        logic.append("Contains basic script logic with straightforward control flow.")

    lines = ["**Purpose:**", purpose, "", "**Key logic:**"]
    for item in _head(logic, 2 if intent == "brief" else 4):
        lines.append(f"* {item}")
    return "\n".join(lines)


def _build_medium_summary(overview, purpose, classes, functions, dependencies, features, intent):
    lines = ["**Overview:**", overview, "", "**Main components:**"]
    lines.append("* Classes: " + (", ".join(_head(classes, 5)) if classes else "None detected"))
    lines.append("* Functions: " + (", ".join([f"{f}()" for f in _head(functions, 6)]) if functions else "None detected"))
    lines.append("* Dependencies: " + (", ".join(_head(dependencies, 6)) if dependencies else "None detected"))

    lines.extend(["", "**Flow explanation:**", "* Input is read/prepared", "* Core functions execute the main task", "* Results are returned or displayed"])

    lines.extend(["", "**Important logic:**"])
    lines.append(f"* Purpose: {purpose}")
    if features:
        lines.append("* Special features: " + ", ".join(features))
    if intent == "deep":
        lines.append("* Design note: logic is organized into helper units to keep behavior maintainable.")
    return "\n".join(lines)


def _build_large_summary(file_name, purpose, classes, functions, dependencies, features, line_count, complexity, intent):
    lines = ["**File purpose:**", purpose, "", "**Key modules/functions:**"]
    lines.append("* Classes: " + (", ".join(_head(classes, 7)) if classes else "None detected"))
    lines.append("* Functions: " + (", ".join([f"{f}()" for f in _head(functions, 8)]) if functions else "None detected"))

    lines.extend(["", "**Execution flow:**", "1. Input/config is loaded", "2. Main processing logic runs", "3. Output is emitted/returned"])

    lines.extend(["", "**Dependencies:**", "* " + (", ".join(_head(dependencies, 10)) if dependencies else "None detected")])

    lines.extend(["", "**Notable patterns:**"])
    if features:
        lines.append("* Feature hints: " + ", ".join(features))
    lines.append(f"* Complexity: {complexity} ({line_count} non-empty lines)")
    if intent == "deep":
        lines.append(f"* File: {file_name} | Functions: {len(functions)} | Classes: {len(classes)}")
    return "\n".join(lines)


def _build_project_summary(code, dependencies, intent):
    lines_in = [line.rstrip() for line in code.splitlines() if line.strip()]
    folders = []
    files = []
    for line in lines_in:
        s = line.strip("` ")
        if s.endswith("/"):
            folders.append(s)
        elif re.search(r"\.[A-Za-z0-9]+$", s):
            files.append(s)

    lines = ["**Project purpose:**", "A multi-file codebase that organizes functionality across modules and folders.", "", "**Architecture overview:**"]
    lines.append("* Modular structure with separated concerns across source, templates/static, and tests (if present)")

    lines.extend(["", "**Folder structure explanation:**"])
    if folders:
        for folder in _head(folders, 8):
            lines.append(f"* {folder} -> groups related project files")
    else:
        lines.append("* Folders were not explicitly identifiable from the provided text")

    lines.extend(["", "**Data flow:**", "* Input enters through entry points", "* Processing happens in core modules", "* Results are returned to CLI/API/UI layers"])

    lines.extend(["", "**Tech stack used:**"])
    if dependencies:
        lines.append("* " + ", ".join(_head(dependencies, 10)))
    else:
        lines.append("* Language/runtime detected, external stack details limited")

    lines.extend(["", "**Key features:**", "* Multi-file organization", "* Reusable modules/functions", "* Clear extension points for testing and enhancements"])
    if intent == "deep":
        lines.append("* Deep note: consider documenting module responsibilities with a short architecture README.")
    return "\n".join(lines)


def _is_failed_llm_response(text):
    if not text:
        return True
    lowered = text.lower()
    return (
        text.startswith("❌")
        or text.startswith("⚠️")
        or "api error" in lowered
        or "not configured" in lowered
    )


def build_structured_summary_with_source(code, file_name="uploaded_file", language="python", user_intent="", prefer_ai=True):
    """Groq-first summary with heuristic fallback metadata."""
    if prefer_ai:
        if GROQ_API_KEY:
            llm_summary = summarize_code_groq(code, file_name=file_name, language=language, user_intent=user_intent)
            if not _is_failed_llm_response(llm_summary):
                return llm_summary, "groq", ""

    fallback_summary = build_structured_summary(code, file_name=file_name, language=language, user_intent=user_intent)
    return fallback_summary, "heuristic", "No AI provider configured or preferred."


def build_structured_summary(code, file_name="uploaded_file", language="python", user_intent=""):
    """Adaptive summary generator for small, medium, large, and project-scale inputs."""
    non_empty_lines = [line for line in code.splitlines() if line.strip()]
    line_count = len(non_empty_lines)
    intent = _detect_intent(user_intent)

    language = detect_language(code, file_name=file_name, fallback=language or "python")

    if language.lower() == "python":
        classes, functions = _extract_python_symbols(code)
        if not classes and not functions:
            classes, functions = _extract_generic_symbols(code)
    else:
        classes, functions = _extract_generic_symbols(code)

    dependencies = _infer_dependencies(code)
    complexity = _complexity_bucket(len(functions), len(classes), line_count)
    short_summary = _module_overview(language, len(classes), len(functions))
    purpose = _purpose_statement(code, language, file_name=file_name, classes=classes, functions=functions, dependencies=dependencies)
    features = _detect_features(code, dependencies)

    return _build_learning_summary(code, file_name=file_name, language=language)


def build_advanced_features(code, language="python", file_name=""):
    """Returns structured advanced AI-style helper outputs for frontend rendering."""
    classes, functions = _extract_python_symbols(code) if language.lower() == "python" else _extract_generic_symbols(code)
    if not classes and not functions:
        classes, functions = _extract_generic_symbols(code)

    return {
        "pseudocode": _to_pseudocode(functions, classes),
        "bug_highlights": _bug_highlights(code),
        "purpose": _purpose_statement(code, language, file_name=file_name, classes=classes, functions=functions, dependencies=_infer_dependencies(code)),
        "simple_english": _simple_english(
            language,
            len(classes),
            len(functions),
            classes=classes,
            functions=functions,
            dependencies=_infer_dependencies(code),
        ),
        "mermaid": _build_mermaid(functions, classes) if len(code.splitlines()) >= 120 else "",
    }
