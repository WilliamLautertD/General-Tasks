# General Tasks

A collection of utility scripts for everyday research workflows.

---

## rename_pdfs.py

Automatically renames academic PDF files to `FirstAuthorLastName_Year.pdf` by extracting the first author and publication year directly from the PDF text.

**Example:**
```
s41592-024-02189-7.pdf  →  Deng_2024.pdf
journal.pbio.3001115.pdf  →  MacLean_2021.pdf
mmc8.pdf  →  Liang_2023.pdf
```

### Requirements

Install [poppler](https://poppler.freedesktop.org/) for `pdftotext`:

```bash
# macOS
brew install poppler

# Ubuntu / Debian
sudo apt install poppler-utils
```

### Usage

```bash
# Rename all PDFs in the current directory (recursive)
python3 rename_pdfs.py

# Rename PDFs in a specific folder
python3 rename_pdfs.py /path/to/folder

# Preview renames without applying them
python3 rename_pdfs.py --dry-run
python3 rename_pdfs.py /path/to/folder --dry-run
```

### How it works

1. Extracts text from the first two pages of each PDF using `pdftotext`
2. Detects the publication year from patterns like `Published online: 15 January 2020`, copyright symbols, or citation lines
3. Identifies the first author using three strategies:
   - **Elsevier-style** "Authors" section header
   - **Nature-style** lone name line followed by `, NextAuthor`
   - **General** comma-separated author list (handles multi-word names and mixed-case surnames like MacLean)
4. Renames the file; appends `_2`, `_3`, etc. if a collision occurs
