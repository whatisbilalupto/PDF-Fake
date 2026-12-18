"""Minimal OAI-PMH metadata harvester for institutional thesis repositories.

Fetches thesis metadata only (title, creator, date, identifier) without
downloading or mirroring raw PDFs. Supply your verified OAI-PMH endpoint via
--endpoint or the OAI_ENDPOINT environment variable.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Dict, List, Optional

import requests

NS = {
    "oai": "http://www.openarchives.org/OAI/2.0/",
    "dc": "http://purl.org/dc/elements/1.1/",
}


def harvest_batch(
    endpoint: str,
    metadata_prefix: str = "oai_dc",
    max_records: int = 25,
    timeout: int = 30,
) -> List[Dict[str, object]]:
    records: List[Dict[str, object]] = []
    resumption_token: Optional[str] = None

    while len(records) < max_records:
        if resumption_token:
            params = {"verb": "ListRecords", "resumptionToken": resumption_token}
        else:
            params = {"verb": "ListRecords", "metadataPrefix": metadata_prefix}

        resp = requests.get(endpoint, params=params, timeout=timeout)
        resp.raise_for_status()
        root = ET.fromstring(resp.text)

        for rec in root.findall(".//oai:record", NS):
            header = rec.find("oai:header", NS)
            if header is None or header.attrib.get("status") == "deleted":
                continue

            oai_id = header.findtext("oai:identifier", default="", namespaces=NS)
            dc_el = rec.find(".//dc:title/..", NS)
            if dc_el is None:
                continue

            records.append(
                {
                    "oai_id": oai_id,
                    "title": dc_el.findtext("dc:title", default="", namespaces=NS).strip(),
                    "authors": [e.text.strip() for e in dc_el.findall("dc:creator", NS) if e.text],
                    "date": dc_el.findtext("dc:date", default="", namespaces=NS).strip(),
                    "subjects": [e.text.strip() for e in dc_el.findall("dc:subject", NS) if e.text],
                    "identifiers": [
                        e.text.strip() for e in dc_el.findall("dc:identifier", NS) if e.text
                    ],
                }
            )
            if len(records) >= max_records:
                break

        token_el = root.find(".//oai:resumptionToken", NS)
        resumption_token = token_el.text.strip() if (token_el is not None and token_el.text) else None
        if not resumption_token:
            break

    return records


def main() -> int:
    parser = argparse.ArgumentParser(description="Harvest thesis metadata via OAI-PMH")
    parser.add_argument("--endpoint", default=os.environ.get("OAI_ENDPOINT", ""))
    parser.add_argument("--max-records", type=int, default=25)
    parser.add_argument("--out", default="staging/shodhganga_metadata.json")
    args = parser.parse_args()

    if not args.endpoint:
        print("Error: pass --endpoint or set OAI_ENDPOINT env var.", file=sys.stderr)
        return 2

    out_path = Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)

    try:
        items = harvest_batch(endpoint=args.endpoint, max_records=args.max_records)
    except Exception as exc:
        print(f"Harvest failed: {exc}", file=sys.stderr)
        return 1

    out_path.write_text(json.dumps(items, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"Saved {len(items)} metadata records to {out_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
