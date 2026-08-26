import io
import os
import zipfile
from pathlib import Path

import requests
import typer
from rich import print

app = typer.Typer()

API_URL = "http://127.0.0.1:5000/summarize"


def _zip_directory(directory: Path) -> Path:
    archive_path = directory.parent / f"{directory.name}.zip"
    with zipfile.ZipFile(archive_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for root, _, files in os.walk(directory):
            for file_name in files:
                full_path = Path(root) / file_name
                rel_path = full_path.relative_to(directory.parent)
                zf.write(full_path, arcname=str(rel_path))
    return archive_path


@app.command()
def summarize(
    file_path: str = typer.Argument(..., help="Path to a code file, folder, or ZIP project archive."),
    language: str = typer.Option("python", "--language", "-l", help="Language hint for the summarizer."),
    project: bool = typer.Option(False, "--project", "-p", help="Treat the input as a project folder or ZIP archive."),
):
    """Send a code snippet or project archive to the Code Summarizer API."""
    try:
        target = Path(os.path.abspath(os.path.expanduser(file_path)))
        print(f"[bold blue]📂 Target:[/bold blue] {target}")

        if not target.exists():
            print(f"[red]❌ Error: Path not found: {target}[/red]")
            raise typer.Exit(code=1)

        if target.is_dir() and project:
            zip_path = _zip_directory(target)
            print(f"[bold blue]🗜️ Creating ZIP for project upload:[/bold blue] {zip_path}")
            target = zip_path
            project = True

        if target.suffix.lower() == ".zip" or project:
            print("[bold blue]🔄 Sending project archive to summarizer API...[/bold blue]")
            with open(target, "rb") as f:
                payload = {"project_file": (target.name, f.read(), "application/zip")}
                response = requests.post(API_URL, files=payload, timeout=120)

            print(f"🔍 API Response Status: {response.status_code}")
            if response.status_code == 200:
                data = response.json()
                summary = data.get("summary", "No summary available.")
                project_files = data.get("project_files", [])
                print(f"\n[bold yellow]📝 Project Overview:[/bold yellow] {summary}\n")
                if project_files:
                    print("[bold]Files found:[/bold]")
                    for item in project_files[:12]:
                        print(f" - {item}")
            else:
                print(f"[red]❌ Error: {response.status_code} - {response.text}[/red]")
            return

        with open(target, "r", encoding="utf-8", errors="replace") as f:
            code = f.read()

        if not code.strip():
            print("[red]⚠️ Error: The file is empty![/red]")
            return

        print("[bold blue]🔄 Sending code to summarizer API...[/bold blue]")
        response = requests.post(
            API_URL,
            json={"code": code, "language": language, "file_name": target.name},
            timeout=120,
        )

        print(f"🔍 API Response Status: {response.status_code}")
        if response.status_code == 200:
            summary = response.json().get("summary", "No summary available.")
            print(f"\n[bold yellow]📝 Summary:[/bold yellow] {summary}\n")
        else:
            print(f"[red]❌ Error: {response.status_code} - {response.text}[/red]")

    except FileNotFoundError:
        print(f"[red]❌ Error: File not found at {target}![/red]")
    except requests.RequestException as exc:
        print(f"[red]❌ Connection error: {exc}[/red]")


if __name__ == "__main__":
    app()
