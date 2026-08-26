# Code Summarizer

A Flask-based code summarization and learning assistant that analyzes pasted code or uploaded files and returns a beginner-friendly explanation with structured sections.

## Features

- Paste code directly in the browser
- Upload source files for summarization
- Detects code language and file type
- Produces a structured teaching format:
  - Project / Code Summary
  - Key Components
  - Pseudocode
  - Step-by-Step Explanation
  - Execution Flow
  - Issues Detected
  - Improved Code
  - Learning Tip
- Uses Groq API when configured
- Falls back to local heuristics when AI is unavailable
- Ready for Vercel deployment

## Tech Stack

- Python
- Flask
- Requests
- python-dotenv
- Groq API
- Tree-sitter

## Project Structure

```text
.
├── app.py
├── wsgi.py
├── vercel.json
├── requirements.txt
├── README.md
├── static/
│   ├── css/
│   └── js/
├── templates/
├── src/
│   ├── summarize.py
│   ├── parse_code.py
│   ├── review.py
│   └── main.py
├── tests/
└── ...
```

## Local Setup

1. Create and activate a virtual environment

```bash
python -m venv .venv
.venv\Scripts\activate
```

2. Install dependencies

```bash
pip install -r requirements.txt
```

3. Set environment variables

Create a `.env` file locally for development:

```env
GROQ_API_KEY=your_groq_api_key
GROQ_MODEL=llama-3.3-70b-versatile
```

4. Run the app

```bash
python app.py
```

Then open:

```text
http://127.0.0.1:5000/
```

## Vercel Deployment

1. Push this repo to GitHub.
2. Import the repo into Vercel.
3. Add environment variables in the Vercel dashboard:
   - `GROQ_API_KEY`
   - `GROQ_MODEL`
4. Deploy the project.

## Notes

- Keep API keys in environment variables, not inside the repository.
- The app includes a fallback mode when Groq is unavailable, so it continues to provide a summary locally.

## License

This project is provided as-is for educational and personal use.
