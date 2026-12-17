#!/usr/bin/env python3
"""Build a durable ESMAO noticeboard baseline from the verified Actions artifact."""
import json
import hashlib
from pathlib import Path
from collections import Counter

artifact_dir = Path("artifact")
candidates = list(artifact_dir.rglob("municipality_discovery.json"))
if len(candidates) != 1:
    raise SystemExit(f"Expected exactly one municipality_discovery.json, found {len(candidates)}")
source_path = candidates[0]
source_bytes = source_path.read_bytes()
source = json.loads(source_bytes)

if source.get("complete") is not True:
    raise SystemExit("Discovery artifact is not marked complete")
items = [x for x in source.get("items", []) if x.get("section") == "uradna_tabula"]
if len(items) != 197:
    raise SystemExit(f"Expected 197 noticeboard entries from the verified baseline, found {len(items)}")
if not all(x.get("success") is True for x in items):
    raise SystemExit("At least one noticeboard detail page was not successfully retrieved")
urls = [x.get("url") for x in items]
if None in urls or len(set(urls)) != len(urls):
    raise SystemExit("Noticeboard URLs are missing or duplicated")

rows = []
for item in items:
    rows.append({
        "url": item["url"],
        "title": item.get("title") or item.get("list_title"),
        "published_date": item.get("published_date"),
        "updated_date": item.get("updated_date"),
        "attachments": [
            {"label": a.get("text"), "url": a.get("url")}
            for a in item.get("attachments", [])
            if a.get("url")
        ],
    })

attachment_urls = {
    a["url"] for item in rows for a in item["attachments"]
}
baseline = {
    "schema_version": 1,
    "baseline_date": "2026-12-17",
    "source": "https://lietavska-lucka.esmao.sk/edem/noticeboard",
    "source_workflow_run_id": 50020015080,
    "source_artifact_id": 17101411191,
    "source_discovery_checked_at_utc": source.get("checked_at_utc"),
    "status": "complete",
    "scope": "All noticeboard entries returned by the complete eSMAO discovery run on 2026-12-17; this is a monitoring baseline, not a full historical archive.",
    "item_count": len(rows),
    "unique_item_urls": len(set(urls)),
    "attachment_reference_count": sum(len(x["attachments"]) for x in rows),
    "unique_attachment_urls": len(attachment_urls),
    "field_description": "Each item stores its canonical detail URL, title, publication/update dates and attachment labels/URLs. Document contents and OCR text remain in the source artifact and are not copied into this compact baseline.",
    "items": rows,
}
out = Path("data/esmao_noticeboard_baseline_2026-12-17.json")
out.parent.mkdir(parents=True, exist_ok=True)
encoded = json.dumps(baseline, ensure_ascii=False, indent=2) + "\n"
out.write_text(encoded, encoding="utf-8")
print(json.dumps({
    "output": str(out),
    "items": len(rows),
    "attachment_references": baseline["attachment_reference_count"],
    "unique_attachment_urls": len(attachment_urls),
    "source_sha256": hashlib.sha256(source_bytes).hexdigest(),
    "output_bytes": out.stat().st_size,
    "published_dates": dict(Counter(x["published_date"] for x in rows)),
}, ensure_ascii=False))
