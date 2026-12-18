"""Orchestrate a deterministic PDF audit and save an UNVERIFIED staging JSON report.

Never writes directly to data/verified/ — human verification is required before
promoting any record to the public GitHub Pages site.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path

import fitz  # PyMuPDF
import requests

from check_citations import verify_dois_crossref
from check_metadata import inspect_pdf_metadata
from check_numerics import analyze_numerics


def extract_full_text(pdf_path: Path) -> str:
    doc = fitz.open(pdf_path)
    try:
        return "\n".join(page.get_text("text") for page in doc)
    finally:
        doc.close()


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def main() -> int:
    parser = argparse.ArgumentParser(description="Run forensic checks on a thesis PDF")
    src = parser.add_mutually_exclusive_group(required=True)
    src.add_argument("--pdf", help="Path to local PDF file")
    src.add_argument("--url", help="Temporary PDF URL (downloaded and deleted after scan)")
    parser.add_argument("--id", default="", help="Record ID (defaults to short SHA-256)")
    parser.add_argument("--title", default="Untitled Thesis")
    parser.add_argument("--university", default="Unspecified University")
    parser.add_argument("--department", default="")
    parser.add_argument("--year", type=int, default=0)
    parser.add_argument("--handle", default="", help="Official repository handle URL")
    parser.add_argument("--skip-crossref", action="store_true")
    parser.add_argument("--out-dir", default="staging")
    args = parser.parse_args()

    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    temp_file = None
    try:
        if args.url:
            resp = requests.get(args.url, timeout=60)
            resp.raise_for_status()
            temp_file = tempfile.NamedTemporaryFile(suffix=".pdf", delete=False)
            temp_file.write(resp.content)
            temp_file.close()
            pdf_path = Path(temp_file.name)
        else:
            pdf_path = Path(args.pdf)
            if not pdf_path.exists():
                print(f"PDF not found: {pdf_path}", file=sys.stderr)
                return 1

        file_hash = sha256_file(pdf_path)
        record_id = args.id or f"thesis_{file_hash[:12]}"
        text = extract_full_text(pdf_path)

        meta_res = inspect_pdf_metadata(pdf_path)
        num_res = analyze_numerics(text)
        cite_res = (
            {"sampled_doi_count": 0, "resolved_count": 0, "unresolved_dois": [], "flags": []}
            if args.skip_crossref
            else verify_dois_crossref(text)
        )

        all_flags = meta_res["flags"] + num_res["flags"] + cite_res["flags"]
        has_review = any(f.get("severity") == "review" for f in all_flags)

        report = {
            "id": record_id,
            "is_demo": False,
            "verification_status": "unverified_staging",
            "audited_at": datetime.now(timezone.utc).isoformat(),
            "pdf_sha256": file_hash,
            "title": args.title,
            "university": args.university,
            "department": args.department,
            "year": args.year or None,
            "handle_url": args.handle,
            "overall_status": "needs_review" if has_review else "no_strong_signals",
            "summary": (
                f"{len(all_flags)} automated signal(s) logged for manual review. "
                "Automated checks do not constitute proof of misconduct."
            ),
            "flags": all_flags,
            "checks": {
                "metadata": meta_res,
                "citations": cite_res,
                "numerics": num_res,
            },
            "author_response": None,
        }

        out_path = out_dir / f"{record_id}.json"
        out_path.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
        print(f"Wrote unverified staging report to {out_path}")
        return 0
    finally:
        if temp_file is not None:
            try:
                Path(temp_file.name).unlink(missing_ok=True)
            except OSError:
                pass


if __name__ == "__main__":
    raise SystemExit(main())
