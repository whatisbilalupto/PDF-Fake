"""Extract DOIs from PDF text and check resolution against Crossref API."""

from __future__ import annotations

import os
import re
import time
from typing import Any, Dict, List

import requests

DOI_REGEX = re.compile(r"\b(10\.\d{4,9}/[-._;()/:A-Z0-9]+)\b", re.IGNORECASE)


def extract_dois(text: str, max_dois: int = 40) -> List[str]:
    seen = set()
    dois: List[str] = []
    for match in DOI_REGEX.findall(text):
        cleaned = match.rstrip(".,;:)]}>'\"")
        key = cleaned.lower()
        if key not in seen:
            seen.add(key)
            dois.append(cleaned)
        if len(dois) >= max_dois:
            break
    return dois


def verify_dois_crossref(
    text: str,
    max_dois: int = 40,
    delay_sec: float = 0.2,
    timeout: int = 10,
) -> Dict[str, Any]:
    dois = extract_dois(text, max_dois=max_dois)
    base_api = os.environ.get("CROSSREF_API_BASE", "https://api.crossref.org/works/")
    contact = os.environ.get("CROSSREF_MAILTO", "")
    headers = {"User-Agent": f"PDF-Fake-Audit/0.1 ({contact or 'research-audit'})"}

    resolved = 0
    unresolved: List[str] = []
    errors: List[str] = []

    for doi in dois:
        try:
            resp = requests.get(f"{base_api}{doi}", headers=headers, timeout=timeout)
            if resp.status_code == 200:
                resolved += 1
            elif resp.status_code == 404:
                unresolved.append(doi)
            else:
                errors.append(f"{doi} (HTTP {resp.status_code})")
        except requests.RequestException as exc:
            errors.append(f"{doi} ({type(exc).__name__})")
        time.sleep(delay_sec)

    flags: List[Dict[str, str]] = []
    if unresolved:
        flags.append(
            {
                "code": "UNRESOLVED_DOIS",
                "severity": "review",
                "detail": f"{len(unresolved)} of {len(dois)} sampled DOIs returned 404 on Crossref; verify manually for typos or non-Crossref prefixes.",
            }
        )

    return {
        "sampled_doi_count": len(dois),
        "resolved_count": resolved,
        "unresolved_dois": unresolved,
        "network_errors": errors,
        "flags": flags,
    }
