import json
import requests
import xml.etree.ElementTree as ET
from datetime import datetime, timezone

URL = "https://www.lietavskalucka.sk/get_rss.php?id=5_atom"
out = {
    "checked_at_utc": datetime.now(timezone.utc).isoformat(),
    "url": URL,
    "status": None,
    "final_url": None,
    "content_type": None,
    "bytes": 0,
    "is_xml": False,
    "items": [],
    "error": None,
}
try:
    r = requests.get(URL, headers={"User-Agent": "Mozilla/5.0 (compatible; LietavskaLuckaMonitor/1.0)"}, timeout=35)
    out.update(status=r.status_code, final_url=r.url, content_type=r.headers.get("content-type"), bytes=len(r.content))
    r.raise_for_status()
    root = ET.fromstring(r.content)
    out["is_xml"] = True
    for node in root.findall(".//item"):
        out["items"].append({
            "title": node.findtext("title"),
            "link": node.findtext("link"),
            "pubDate": node.findtext("pubDate"),
            "description": node.findtext("description"),
        })
    # Atom fallback
    ns = {"a": "http://www.w3.org/2005/Atom"}
    if not out["items"]:
        for node in root.findall(".//a:entry", ns):
            link = node.find("a:link", ns)
            out["items"].append({
                "title": node.findtext("a:title", default="", namespaces=ns),
                "link": link.attrib.get("href") if link is not None else None,
                "pubDate": node.findtext("a:updated", default="", namespaces=ns),
                "description": node.findtext("a:summary", default="", namespaces=ns),
            })
except Exception as e:
    out["error"] = f"{type(e).__name__}: {e}"
print(json.dumps(out, ensure_ascii=False, indent=2))
from pathlib import Path
Path("diagnostics").mkdir(exist_ok=True)
Path("diagnostics/council_rss_test.json").write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
if out["error"] or out["status"] != 200 or not out["is_xml"]:
    raise SystemExit(1)
