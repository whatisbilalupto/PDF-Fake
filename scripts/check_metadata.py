"""Extract PDF metadata, structural counts, and basic anomaly signals."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, List

import fitz  # PyMuPDF


def inspect_pdf_metadata(pdf_path: Path) -> Dict[str, Any]:
    doc = fitz.open(pdf_path)
    try:
        meta = doc.metadata or {}
        page_count = doc.page_count
        image_count = sum(len(page.get_images(full=False)) for page in doc)
        total_chars = sum(len(page.get_text("text")) for page in doc)
        avg_chars_per_page = round(total_chars / page_count, 1) if page_count else 0.0

        flags: List[Dict[str, str]] = []
        created = (meta.get("creationDate") or "").strip()
        modified = (meta.get("modDate") or "").strip()

        if created and modified and created != modified:
            flags.append(
                {
                    "code": "META_MODIFIED_AFTER_CREATION",
                    "severity": "info",
                    "detail": f"modDate ({modified}) differs from creationDate ({created}); common after editing/signing.",
                }
            )
        if page_count > 0 and avg_chars_per_page < 100:
            flags.append(
                {
                    "code": "LOW_EXTRACTED_TEXT",
                    "severity": "info",
                    "detail": f"Average {avg_chars_per_page} chars/page; PDF may be scanned and require OCR.",
                }
            )

        return {
            "page_count": page_count,
            "image_count": image_count,
            "avg_chars_per_page": avg_chars_per_page,
            "producer": meta.get("producer") or "",
            "creator": meta.get("creator") or "",
            "creation_date": created,
            "mod_date": modified,
            "flags": flags,
        }
    finally:
        doc.close()
