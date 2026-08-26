from flask import Flask, request, render_template, jsonify
import os
import tempfile
from src.parse_code import parse_code
from src.summarize import build_structured_summary_with_source, build_advanced_features, looks_like_code

app = Flask(__name__)

@app.get("/health")
def health_check():
    return jsonify({"status": "ok"}), 200

@app.route('/')
def index():
    return render_template('index.html')

@app.route('/summarize', methods=['POST'])
def summarize():
    """Handles both chat-style JSON requests and web file uploads."""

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
