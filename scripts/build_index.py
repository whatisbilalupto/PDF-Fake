"""Compile human-verified JSON records in data/verified/ into site/data/index.json."""

from __future__ import annotations

import json
import shutil
from datetime import datetime, timezone
from pathlib import Path


def main() -> int:
    verified_dir = Path("data/verified")
    site_data_dir = Path("site/data")
    records_out_dir = site_data_dir / "records"

    if site_data_dir.exists():
        shutil.rmtree(site_data_dir)
    records_out_dir.mkdir(parents=True, exist_ok=True)

    index_items = []
    if verified_dir.exists():
        for path in sorted(verified_dir.glob("*.json")):
            data = json.loads(path.read_text(encoding="utf-8"))
            shutil.copy2(path, records_out_dir / path.name)
            index_items.append(
                {
                    "id": data.get("id", path.stem),
                    "file": f"data/records/{path.name}",
                    "is_demo": bool(data.get("is_demo", False)),
                    "title": data.get("title", "Untitled"),
                    "university": data.get("university", "Unknown"),
                    "department": data.get("department", ""),
                    "year": data.get("year"),
                    "handle_url": data.get("handle_url", ""),
                    "overall_status": data.get("overall_status", "no_strong_signals"),
                    "flag_codes": [f.get("code", "") for f in data.get("flags", [])],
                    "flag_count": len(data.get("flags", [])),
                    "summary": data.get("summary", ""),
                    "author_response": data.get("author_response"),
                }
            )

    payload = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "total_records": len(index_items),
        "records": index_items,
    }
    (site_data_dir / "index.json").write_text(
        json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    print(f"Built site/data/index.json with {len(index_items)} verified record(s).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
