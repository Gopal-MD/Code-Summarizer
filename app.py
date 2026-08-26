from flask import Flask, request, render_template, jsonify
import os
import tempfile
import uuid
import zipfile
from src.parse_code import parse_code
from src.summarize import (
    build_structured_summary_with_source,
    build_advanced_features,
    looks_like_code,
    summarize_project_files,
    detect_language,
)

app = Flask(__name__)
PROJECT_STORAGE = {}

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
    if selected_file and project_id and project_id in PROJECT_STORAGE:
        project_root = PROJECT_STORAGE[project_id]['root']
        relative_candidate = os.path.normpath(selected_file)
        if relative_candidate.startswith('..'):
            return jsonify({"error": "Invalid project file path"}), 400

        file_path = os.path.join(project_root, relative_candidate)
        if not os.path.isfile(file_path):
            return jsonify({"error": "Selected file not found in project"}), 400

        with open(file_path, 'r', encoding='utf-8', errors='replace') as source_file:
            content = source_file.read()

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

        temp_dir = tempfile.mkdtemp(prefix='project_summary_')
        archive_path = os.path.join(temp_dir, project_file.filename)
        project_file.save(archive_path)

        try:
            with zipfile.ZipFile(archive_path, 'r') as archive:
                archive.extractall(temp_dir)
                project_files = sorted([
                    name for name in archive.namelist()
                    if not name.endswith('/')
                    and not name.startswith('__MACOSX/')
                    and not name.startswith('.git/')
                ])
        except zipfile.BadZipFile:
            return jsonify({"error": "Invalid ZIP project upload"}), 400

        project_id = uuid.uuid4().hex
        PROJECT_STORAGE[project_id] = {"root": temp_dir, "files": project_files}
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

        with tempfile.NamedTemporaryFile(delete=False, suffix=os.path.splitext(file.filename)[1]) as tmp:
            file.save(tmp.name)
            file_path = tmp.name

        try:
            tree = parse_code(file_path, language)
            code_snippet = tree.root_node.text.decode('utf-8', errors='replace')
        except Exception:
            try:
                with open(file_path, 'r', encoding='utf-8', errors='replace') as source_file:
                    code_snippet = source_file.read()
            except Exception:
                return jsonify({"error": "Failed to parse code"}), 500
        finally:
            if os.path.exists(file_path):
                os.remove(file_path)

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
