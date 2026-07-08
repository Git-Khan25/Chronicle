"""
readers.py - Extract text (with page numbers where possible) from chapter
documents, so it can be pasted into a manual continuity-check prompt.

PDF: real page numbers, since PDF is a fixed-layout format (pdfplumber
     gives us this natively).

DOCX: page numbers are only approximate. Word's actual pagination is
     calculated at render/print time based on fonts, margins, and window
     size -- it is NOT stored in the .docx file itself. The only page
     breaks we can detect are EXPLICIT manual page breaks the writer
     inserted (Ctrl+Enter in Word). If your chapter has none of those,
     this will treat the whole chapter as "Page 1". For reliable page
     numbers, export/print your chapter to PDF before running a
     continuity check.
"""

import pdfplumber
from docx import Document
from docx.oxml.ns import qn


def extract_pdf_pages(file_path):
    """Returns a list of (page_number, text) tuples, 1-indexed."""
    pages = []
    with pdfplumber.open(file_path) as pdf:
        for i, page in enumerate(pdf.pages, start=1):
            text = page.extract_text() or ""
            pages.append((i, text))
    return pages


def extract_docx_pages(file_path):
    """
    Returns a list of (page_number, text) tuples, based on explicit
    manual page breaks only. If none are found, returns a single
    page containing the whole document.
    """
    doc = Document(file_path)
    pages = []
    current_page_text = []
    page_num = 1

    for para in doc.paragraphs:
        # check each run for an explicit page break
        broke_here = False
        for run in para.runs:
            brs = run._element.findall(qn("w:br"))
            for br in brs:
                if br.get(qn("w:type")) == "page":
                    broke_here = True

        if broke_here:
            current_page_text.append(para.text)
            pages.append((page_num, "\n".join(current_page_text)))
            page_num += 1
            current_page_text = []
        else:
            current_page_text.append(para.text)

    # remaining text after the last break (or the whole doc if no breaks)
    if current_page_text:
        pages.append((page_num, "\n".join(current_page_text)))

    return pages


def get_chapter_pages(file_path):
    """
    Dispatches to the right extractor based on file extension.
    Returns list of (page_number, text) tuples.
    Raises ValueError for unsupported file types.
    """
    lower = file_path.lower()
    if lower.endswith(".pdf"):
        return extract_pdf_pages(file_path)
    elif lower.endswith(".docx"):
        return extract_docx_pages(file_path)
    else:
        raise ValueError("Unsupported file type. Please use .pdf or .docx")


def format_pages_with_markers(pages):
    """
    Turns [(1, "text..."), (2, "text...")] into a single string with
    [Page N] markers, ready to paste into a continuity-check prompt.
    """
    chunks = []
    for page_num, text in pages:
        chunks.append(f"[Page {page_num}]\n{text.strip()}")
    return "\n\n".join(chunks)


def count_words(file_path):
    """
    Reads a chapter's .docx/.pdf file and returns its total word count.
    Returns None if the file can't be read.
    """
    try:
        pages = get_chapter_pages(file_path)
        full_text = " ".join(text for _, text in pages)
        return len(full_text.split())
    except Exception:
        return None
