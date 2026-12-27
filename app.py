from flask import Flask, request, render_template, jsonify
import os
from io import BytesIO
from threading import Lock
from time import monotonic
from src.tutor import explain
import uuid
import zipfile

from src.summarize import (
    build_structured_summary_with_source,
    build_advanced_features,
    looks_like_code,
    summarize_project_files,
    detect_language,
)

app = Flask(__name__)
PROJECT_STORAGE = {}
PROJECT_LOCK = Lock()
app.config["MAX_CONTENT_LENGTH"] = 5 * 1024 * 1024


@app.errorhandler(413)
def too_large(error):
    return jsonify(error="Use a smaller upload or paste a shorter excerpt."), 413


@app.post("/explain")
def chat():
    data = request.get_json()
    if not isinstance(data, dict):
        return jsonify(error="Expected a JSON object."), 400
    code = data.get("code")
    question = data.get("question", "")
    language = data.get("language", "auto")
    history = data.get("history", [])
    if not isinstance(code, str) or not code.strip() or len(code) > 200000:
        return jsonify(error="Enter up to 200,000 characters of code."), 400
    if not isinstance(question, str) or len(question) > 1500 or not isinstance(language, str) or len(language) > 30:
        return jsonify(error="Check the language and shorten the question."), 400
    if not isinstance(history, list) or not all(isinstance(item, str) for item in history):
        return jsonify(error="Invalid chat history."), 400
    if language == "auto":
        language = detect_language(code, fallback="unknown")
    return jsonify(explain(code, language, question.strip() or "Explain this code.",
                           [item[:1000] for item in history[-6:]]))


def read_archive(stream, selected=None):
    with zipfile.ZipFile(stream) as archive:
        if len(archive.infolist()) > 10000:
            raise ValueError("Too many files")
        if selected is None:
            return sorted(item.filename for item in archive.infolist()
                          if not item.is_dir() and not set(item.filename.split("/")) &
                          {"__MACOSX", ".git", "node_modules", ".venv", "__pycache__"})
        item = archive.getinfo(selected)
        if item.file_size > 800000:
            raise ValueError("File too large")
        return archive.read(item).decode("utf-8-sig")


@app.post("/project")
def project():
    upload = request.files.get("project_file")
    if not upload:
        return jsonify(error="Choose a ZIP file."), 400
    try:
        selected = request.form.get("selected_file")
        result = read_archive(upload.stream, selected)
        return jsonify(code=result) if selected else jsonify(project_files=result)
    except (zipfile.BadZipFile, KeyError, ValueError, RuntimeError, OSError):
        return jsonify(error="Choose a valid ZIP or a smaller UTF-8 source file."), 400


@app.get("/health")
def health_check():
    return jsonify({"status": "ok"}), 200

@app.route('/')
def index():
    return render_template('index.html')

@app.route('/summarize', methods=['POST'])
def summarize():
    """Handles JSON text input, single-file uploads, and uploaded project ZIPs."""

    # JSON mode for CLI/front-end chat requests.
    if request.is_json:
        data = request.get_json() or {}
        code = data.get("code", "")
        language = data.get("language", "python")
        file_name = data.get("file_name", "pasted_code")
        user_intent = data.get("intent", "") or data.get("instruction", "") or data.get("query", "")

        if not code:
            return jsonify({"error": "No code provided"}), 400

        if not looks_like_code(code):
            return jsonify({
                "summary": (
                    "Please paste source code (or upload a file) to generate a structured summary. "
                    "Short chat text like greetings is not analyzed as code."
                ),
                "analysis_source": "none",
                "analysis_note": "Input did not appear to be code.",
                "advanced": {
                    "simple_english": "I can explain what your code does in plain English once you share actual code.",
                    "pseudocode": "",
                    "bug_highlights": [],
                    "mermaid": "",
                },
            })

        summary, analysis_source, analysis_note = build_structured_summary_with_source(
            code,
            file_name=file_name,
            language=language,
            user_intent=user_intent,
            prefer_ai=True,
        )
        advanced = build_advanced_features(code, language=language, file_name=file_name)

        return jsonify({
            "summary": summary,
            "advanced": advanced,
            "analysis_source": analysis_source,
            "analysis_note": analysis_note,
        })

    selected_file = request.form.get('selected_file')
    project_id = request.form.get('project_id')
    if selected_file and project_id:
        with PROJECT_LOCK:
            entry = PROJECT_STORAGE.get(project_id)
        if not entry or monotonic() - entry[0] > 900:
            return jsonify(error="Please upload the project again."), 404
        try:
            content = read_archive(BytesIO(entry[1]), selected_file)
        except (zipfile.BadZipFile, KeyError, ValueError, RuntimeError, OSError):
            return jsonify(error="Cannot read this project file."), 400

        line_start = request.form.get('line_start', '').strip()
        line_end = request.form.get('line_end', '').strip()
        if line_start or line_end:
            try:
                start = int(line_start) if line_start else 1
                end = int(line_end) if line_end else len(content.splitlines())
                lines = content.splitlines()
                excerpt = "\n".join(lines[max(0, start - 1): min(len(lines), end)])
                content = excerpt or content
            except ValueError:
                return jsonify({"error": "Line numbers must be integers"}), 400

        language = detect_language(content, file_name=selected_file, fallback='python')
        summary, analysis_source, analysis_note = build_structured_summary_with_source(
            content,
            file_name=selected_file,
            language=language,
            user_intent=request.form.get('intent', ''),
            prefer_ai=True,
        )
        advanced = build_advanced_features(content, language=language, file_name=selected_file)
        return jsonify({
            "summary": summary,
            "advanced": advanced,
            "analysis_source": analysis_source,
            "analysis_note": analysis_note if analysis_note else f"Selected file: {selected_file}",
            "selected_file": selected_file,
            "project_id": project_id,
        })

    if 'project_file' in request.files:
        project_file = request.files['project_file']
        if project_file.filename == '':
            return jsonify({"error": "No selected project file"}), 400

        suffix = os.path.splitext(project_file.filename)[1].lower()
        if suffix != '.zip':
            return jsonify({"error": "Project upload must be a ZIP file"}), 400

        raw = project_file.read()
        try:
            project_files = read_archive(BytesIO(raw))
        except (zipfile.BadZipFile, ValueError, OSError):
            return jsonify(error="Invalid or oversized ZIP."), 400
        project_id = uuid.uuid4().hex
        with PROJECT_LOCK:
            if len(PROJECT_STORAGE) >= 6:
                PROJECT_STORAGE.pop(next(iter(PROJECT_STORAGE)))
            PROJECT_STORAGE[project_id] = (monotonic(), raw)
        summary = summarize_project_files(project_files)
        return jsonify({
            "summary": summary,
            "project_files": project_files,
            "project_id": project_id,
            "analysis_source": "project",
            "analysis_note": "Project ZIP uploaded. Select a file below for deeper explanation.",
        })

    # Multipart mode for uploaded files from web form.
    if 'code_file' not in request.files:
        return jsonify({"error": "No file part"}), 400

    file = request.files['code_file']
    if file.filename == '':
        return jsonify({"error": "No selected file"}), 400

    if file:
        language = request.form.get('language', 'python')

        code_snippet = file.read().decode("utf-8-sig", errors="replace")

        summary, analysis_source, analysis_note = build_structured_summary_with_source(
            code_snippet,
            file_name=file.filename,
            language=language,
            user_intent=request.form.get("intent", ""),
            prefer_ai=True,
        )
        advanced = build_advanced_features(code_snippet, language=language, file_name=file.filename)

        if request.headers.get("X-Requested-With") == "XMLHttpRequest":
            return jsonify({
                "summary": summary,
                "advanced": advanced,
                "analysis_source": analysis_source,
                "analysis_note": analysis_note,
            })

        return render_template('summary.html', summary=summary)

    return jsonify({"error": "Unsupported request format"}), 400

if __name__ == '__main__':
    app.run(debug=True)
