
# ============================================================
# AURA DOCUMENT INTELLIGENCE
# DEVELOPED BY ASHIQUE ALI
# ============================================================

import os
from pathlib import Path

from pypdf import PdfReader
from docx import Document


BASE_DIR = Path(__file__).resolve().parent

SUPPORTED_EXTENSIONS = {
    ".pdf",
    ".docx",
    ".txt",
    ".md",
    ".py",
    ".json",
    ".csv",
    ".log"
}


def find_document(filename):
    """Find a document inside the AURA project folder."""

    filename = filename.strip().strip('"').strip("'")

    if not filename:
        raise ValueError("Please provide a filename.")

    requested = Path(filename)

    if requested.is_absolute():
        candidate = requested.resolve()

        if not candidate.is_relative_to(BASE_DIR):
            raise PermissionError(
                "For safety, AURA can only read files inside its project folder."
            )

        if candidate.is_file():
            return candidate

    else:
        candidate = (BASE_DIR / requested).resolve()

        if not candidate.is_relative_to(BASE_DIR):
            raise PermissionError("Invalid file path.")

        if candidate.is_file():
            return candidate

        # Search the project folder and its subfolders by filename.
        for root, dirs, files in os.walk(BASE_DIR):
            dirs[:] = [
                folder for folder in dirs
                if folder not in {
                    "aura_env",
                    "__pycache__",
                    ".git"
                }
            ]

            for item in files:
                if item.lower() == requested.name.lower():
                    return Path(root) / item

    raise FileNotFoundError(
        f"Could not find {filename} inside {BASE_DIR}"
    )


def read_pdf(path):
    reader = PdfReader(str(path))

    pages = []

    for number, page in enumerate(reader.pages, start=1):
        content = page.extract_text() or ""

        if content.strip():
            pages.append(
                f"\n--- PAGE {number} ---\n{content}"
            )

    return "\n".join(pages)


def read_word(path):
    document = Document(str(path))

    paragraphs = [
        paragraph.text
        for paragraph in document.paragraphs
        if paragraph.text.strip()
    ]

    for table in document.tables:
        for row in table.rows:
            paragraphs.append(
                " | ".join(cell.text for cell in row.cells)
            )

    return "\n".join(paragraphs)


def read_document(filename):
    """Read a supported document and return its text."""

    try:
        path = find_document(filename)
        extension = path.suffix.lower()

        if extension not in SUPPORTED_EXTENSIONS:
            return "This file format is not supported."

        if extension == ".pdf":
            content = read_pdf(path)

        elif extension == ".docx":
            content = read_word(path)

        else:
            content = path.read_text(
                encoding="utf-8",
                errors="replace"
            )

        if not content.strip():
            return "The document appears to be empty or contains no extractable text."

        return (
            f"DOCUMENT: {path.name}\n"
            f"LOCATION: {path}\n\n"
            f"{content[:30000]}"
        )

    except Exception as error:
        return f"DOCUMENT ERROR: {error}"


def list_documents():
    """List supported documents in the AURA folder."""

    results = []

    for root, dirs, files in os.walk(BASE_DIR):
        dirs[:] = [
            folder for folder in dirs
            if folder not in {
                "aura_env",
                "__pycache__",
                ".git"
            }
        ]

        for filename in files:
            path = Path(root) / filename

            if path.suffix.lower() in SUPPORTED_EXTENSIONS:
                results.append(str(path.relative_to(BASE_DIR)))

    if not results:
        return "No supported documents found in the AURA folder."

    return "AVAILABLE DOCUMENTS:\n" + "\n".join(results[:100])


def summarise_document(filename):
    """Summarise a document through AURA's configured cloud AI brain."""
    content = read_document(filename)
    if content.startswith("DOCUMENT ERROR:") or content.startswith("This file format"):
        return content
    try:
        from agent import run_agent
        prompt = (
            "Summarise the following document accurately. Identify its key points, "
            "important facts, dates, figures, conclusions and any uncertainties. "
            "Do not invent information.\n\nDOCUMENT CONTENT:\n" + content[:24000]
        )
        return run_agent(prompt, [])
    except Exception as error:
        return f"SUMMARY ERROR: {type(error).__name__}: {error}"
