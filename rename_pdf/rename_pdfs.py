#!/usr/bin/env python3
"""
rename_pdfs.py — Rename academic PDF files to FirstAuthorLastName_Year.pdf

Requires: pdftotext  →  brew install poppler

Usage:
    python3 rename_pdfs.py                   # current directory (recursive)
    python3 rename_pdfs.py /path/to/folder   # specified folder (recursive)
    python3 rename_pdfs.py --dry-run         # preview renames without applying
"""

import re
import subprocess
import sys
from pathlib import Path


# ---------------------------------------------------------------------------
# Text extraction
# ---------------------------------------------------------------------------

def extract_text(pdf_path: Path, pages: int = 2) -> str:
    result = subprocess.run(
        ["pdftotext", "-l", str(pages), str(pdf_path), "-"],
        capture_output=True,
        text=True,
    )
    if result.returncode != 0:
        raise RuntimeError(result.stderr.strip() or "pdftotext failed")
    return result.stdout


# ---------------------------------------------------------------------------
# Year detection
# ---------------------------------------------------------------------------

YEAR_PATTERNS = [
    r"Published(?:\s+online)?[:\s]+\d+\s+\w+\s+(20\d{2})",   # Published online: 15 January 2020
    r"Published[:\s]+\w+\s+\d+,\s+(20\d{2})",                 # Published: March 12, 2021
    r"Published[:\s]+\w+\s+(20\d{2})",                         # Published: March 2021
    r"et al\.,\s+\w+\s+\d+,\s+[\d\w]+[–\-][\d\w]+\s+\((20\d{2})\)",  # et al., Science 379, 1–9 (2023)
    r"[©ª]\s*(20\d{2})",                                       # © 2023  or  ª 2023
    r"\((20\d{2})\)",                                           # (2022) in citation lines
    r"\b(20\d{2})\b",                                           # any 20xx
    r"\b(19\d{2})\b",                                           # any 19xx
]


def find_year(text: str) -> str | None:
    for pattern in YEAR_PATTERNS:
        m = re.search(pattern, text, re.IGNORECASE)
        if m:
            return m.group(1)
    return None


# ---------------------------------------------------------------------------
# Author detection
# ---------------------------------------------------------------------------

def clean_author(raw: str) -> str:
    """Strip superscript numbers and special symbols used in author lines."""
    # Use (?:,\d+)* to avoid eating the comma that separates two authors
    raw = re.sub(r"(?<=[a-zA-ZÀ-ÿ])\d+(?:,\d+)*", "", raw)
    raw = re.sub(r"[*†‡☯✉]", "", raw)
    raw = re.sub(r"\bID\b", "", raw)
    return raw.strip()


# A valid name word: starts with a capital, may contain internal capitals (MacLean)
NAME_WORD_RE = re.compile(r"^[A-ZÀ-Ÿ][a-zA-Zà-ÿ\-]+$")

# Matches "J. Voznica" style first-initial authors
INITIAL_RE = re.compile(r"^([A-Z]\.\s+[A-ZÀ-Ÿ][a-zA-Zà-ÿ\-]+)")


def _lastname_from_chunk(chunk: str) -> str | None:
    """Return the last name from a cleaned 'first author' chunk, or None."""
    words = chunk.strip().split()
    if len(words) < 2 or len(words) > 6:
        return None
    # Every word must look like a name component (no ALL_CAPS abbreviations, etc.)
    if not all(NAME_WORD_RE.match(w) or re.match(r"^[A-Z]\.$", w) for w in words):
        return None
    return words[-1]


def find_first_author_lastname(text: str) -> str | None:
    lines = text.split("\n")

    # Strategy 1 — "Authors" section header (e.g. Elsevier graphical-abstract pages)
    for i, line in enumerate(lines):
        if re.fullmatch(r"Authors\s*", line.strip()):
            for j in range(i + 1, min(i + 5, len(lines))):
                candidate = lines[j].strip()
                if candidate:
                    first_chunk = clean_author(candidate.split(",")[0])
                    result = _lastname_from_chunk(first_chunk)
                    if result:
                        return result

    # Strategy 2 — lone full-name line followed by ", NextAuthor" (some Nature papers)
    for i, line in enumerate(lines):
        stripped = line.strip()
        if not stripped:
            continue
        cleaned = clean_author(stripped)
        words = cleaned.split()
        if 2 <= len(words) <= 4 and all(NAME_WORD_RE.match(w) for w in words):
            for j in range(i + 1, min(i + 4, len(lines))):
                next_line = lines[j].strip()
                if next_line:
                    if next_line.startswith(","):
                        return words[-1]
                    break

    # Strategy 3 — typical comma-separated author-list line;
    # split on the first comma and take the last word of that chunk.
    for line in lines:
        if not line.strip() or len(line) > 500:
            continue
        cleaned = clean_author(line.strip())
        if "," not in cleaned:
            continue

        first_chunk = cleaned.split(",")[0]

        # "J. Voznica, ..." style
        m = INITIAL_RE.match(first_chunk.strip())
        if m:
            return m.group(1).strip().split()[-1]

        result = _lastname_from_chunk(first_chunk)
        if result:
            return result

    return None


# ---------------------------------------------------------------------------
# Rename logic
# ---------------------------------------------------------------------------

def sanitize(s: str) -> str:
    """Keep only characters safe for filenames."""
    return re.sub(r"[^\w\-]", "", s)


def rename_pdf(pdf_path: Path, dry_run: bool = False) -> str:
    text = extract_text(pdf_path, pages=2)

    year = find_year(text)
    lastname = find_first_author_lastname(text)

    if not year or not lastname:
        return f"  SKIPPED — could not extract: year={year!r}, lastname={lastname!r}"

    stem = sanitize(f"{lastname}_{year}")
    new_path = pdf_path.parent / f"{stem}.pdf"

    if new_path == pdf_path:
        return "  already correctly named"

    # Avoid collisions with an existing file
    if new_path.exists():
        for i in range(2, 20):
            new_path = pdf_path.parent / f"{stem}_{i}.pdf"
            if not new_path.exists():
                break

    if not dry_run:
        pdf_path.rename(new_path)

    return f"  → {new_path.name}"


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------

def main() -> None:
    positional = [a for a in sys.argv[1:] if not a.startswith("-")]
    dry_run = "--dry-run" in sys.argv

    root = Path(positional[0]) if positional else Path(".")

    if not root.exists():
        print(f"Error: {root} does not exist", file=sys.stderr)
        sys.exit(1)

    if dry_run:
        print("DRY RUN — no files will be renamed\n")

    pdfs = sorted(root.rglob("*.pdf"))
    if not pdfs:
        print(f"No PDF files found in {root}")
        sys.exit(0)

    for pdf in pdfs:
        print(pdf)
        try:
            print(rename_pdf(pdf, dry_run=dry_run))
        except Exception as exc:
            print(f"  ERROR: {exc}")
        print()


if __name__ == "__main__":
    main()
