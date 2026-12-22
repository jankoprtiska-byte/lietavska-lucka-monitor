#!/usr/bin/env python3
"""Shared, conservative Tesseract fallback for PDF pages and image attachments."""
from __future__ import annotations

import os
import re
import shutil
import subprocess
import tempfile
from pathlib import Path


def is_usable_text(value: str | None, min_chars: int = 25) -> bool:
    """Reject empty, tiny, or obviously garbled extraction results."""
    if not isinstance(value, str):
        return False
    compact = re.sub(r"\s+", "", value)
    if len(compact) < min_chars:
        return False
    alnum = sum(ch.isalnum() for ch in compact)
    replacement = compact.count("\ufffd")
    controls = sum(ord(ch) < 32 for ch in compact)
    return (alnum / max(1, len(compact)) >= 0.55
            and replacement / max(1, len(compact)) <= 0.01
            and controls == 0)


def tesseract_available() -> bool:
    return bool(shutil.which("tesseract"))


def ocr_image_bytes(image_bytes: bytes, language: str = "slk+eng",
                    psm: int = 3, timeout: int = 120) -> str | None:
    """Run Tesseract on image bytes; return recognized text or None."""
    executable = shutil.which("tesseract")
    if not executable or not image_bytes:
        return None
    with tempfile.TemporaryDirectory(prefix="ll-ocr-") as directory:
        image_path = Path(directory) / "page.png"
        image_path.write_bytes(image_bytes)
        command = [executable, str(image_path), "stdout", "-l", language,
                   "--oem", "1", "--psm", str(psm)]
        try:
            result = subprocess.run(
                command, check=False, capture_output=True, text=True,
                encoding="utf-8", errors="replace", timeout=timeout,
                env=os.environ.copy(),
            )
        except (OSError, subprocess.TimeoutExpired):
            return None
        if result.returncode != 0:
            return None
        value = result.stdout.strip()
        return value or None


def extract_pdf_text_with_fallback(body: bytes, language: str = "slk+eng",
                                   dpi: int = 300, max_pages: int = 100):
    """Use embedded PDF text first; OCR only pages with missing/poor text.

    Returns (combined_text, method, complete, page_results). Empty/poor pages
    are retained as diagnostics and never silently counted as complete.
    """
    import fitz

    document = fitz.open(stream=body, filetype="pdf")
    page_results = []
    methods = set()
    try:
        if len(document) > max_pages:
            raise ValueError(f"PDF má {len(document)} strán; limit je {max_pages}.")
        for number, page in enumerate(document, 1):
            native = page.get_text("text").strip()
            if is_usable_text(native):
                page_text, method = native, "pymupdf"
            else:
                scale = dpi / 72.0
                pixmap = page.get_pixmap(matrix=fitz.Matrix(scale, scale), alpha=False)
                recognized = ocr_image_bytes(pixmap.tobytes("png"), language=language)
                if is_usable_text(recognized):
                    page_text, method = recognized, "tesseract"
                elif is_usable_text(native, min_chars=8):
                    page_text, method = native, "native_text_low_quality"
                else:
                    page_text, method = "", "unreadable"
            methods.add(method)
            page_results.append({
                "page": number, "text": page_text, "characters": len(page_text),
                "method": method, "complete": is_usable_text(page_text),
            })
    finally:
        document.close()

    text = "\n\n".join(p["text"] for p in page_results if p["text"]).strip()
    complete = bool(page_results) and all(p["complete"] for p in page_results)
    used_native = "pymupdf" in methods or "native_text_low_quality" in methods
    used_ocr = "tesseract" in methods
    if complete:
        method = "pymupdf+tesseract" if used_native and used_ocr else ("tesseract" if used_ocr else "pymupdf")
    elif text:
        method = "pymupdf+tesseract_partial" if used_native and used_ocr else ("tesseract_partial" if used_ocr else "pymupdf_partial")
    else:
        method = "tesseract_unavailable_or_unreadable"
    return text or None, method, complete, page_results


def extract_image_text(body: bytes, language: str = "slk+eng"):
    """OCR a standalone image attachment."""
    value = ocr_image_bytes(body, language=language)
    if is_usable_text(value):
        return value, "tesseract_image", True
    return value, "tesseract_image_partial" if value else "tesseract_image_failed", False


if __name__ == "__main__":
    print("Tesseract available:", tesseract_available())
    print("Usable-text checks:", is_usable_text("Toto je dostatočne dlhý slovenský text na test."), not is_usable_text(""))
