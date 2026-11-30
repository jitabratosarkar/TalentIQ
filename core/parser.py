import re
from pathlib import Path

import fitz


def extract_text_from_pdf(pdf_path: str | Path) -> str:
    """
    Extract text from a PDF resume.

    Args:
        pdf_path: Path to the candidate's PDF resume.

    Returns:
        Extracted and cleaned resume text.

    Raises:
        FileNotFoundError: If the PDF file does not exist.
        ValueError: If the file is invalid or contains no extractable text.
    """
    path = Path(pdf_path)

    if not path.is_file():
        raise FileNotFoundError(f"Resume file not found: {path}")

    if path.suffix.lower() != ".pdf":
        raise ValueError("Only PDF resume files are supported.")

    try:
        with fitz.open(path) as document:
            if document.is_encrypted:
                raise ValueError("The PDF is password-protected.")

            extracted_pages = [
                page.get_text("text")
                for page in document
            ]

    except (fitz.FileDataError, RuntimeError) as exc:
        raise ValueError(f"Unable to read the PDF resume: {exc}") from exc

    raw_text = "\n".join(extracted_pages)

    if not raw_text.strip():
        raise ValueError(
            "No text could be extracted. The PDF may contain scanned images "
            "and require OCR."
        )

    return clean_resume_text(raw_text)


def clean_resume_text(text: str) -> str:
    """
    Normalize resume text while preserving technical terms such as
    C++, C#, .NET, Node.js, and CI/CD.
    """
    if not isinstance(text, str):
        raise TypeError("Resume text must be a string.")

    # Normalize line endings and common whitespace characters.
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    text = text.replace("\u00a0", " ").replace("\t", " ")

    # Remove control characters while retaining newlines and normal spaces.
    text = re.sub(r"[^\S\n]+", " ", text)
    text = re.sub(r"[^\x20-\x7E\n]", " ", text)

    # Collapse excessive blank lines and normalize spacing.
    text = re.sub(r" *\n *", "\n", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    text = re.sub(r" {2,}", " ", text)

    return text.strip()