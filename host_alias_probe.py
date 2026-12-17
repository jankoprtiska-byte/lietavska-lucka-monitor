import json
from datetime import datetime, timezone
from pathlib import Path
import requests

URLS = [
    "https://lietavskalucka.sk/dokumenty-obce.html",
    "https://www.lietavskalucka.sk/dokumenty-obce.html",
    "https://lietavskalucka.sk/download_file_f.php?id=2117111",
    "https://www.lietavskalucka.sk/download_file_f.php?id=2117111",
    "https://lietavskalucka.sk/download_file_f.php?id=2399172",
    "https://www.lietavskalucka.sk/download_file_f.php?id=2399172",
    "https://lietavskalucka.sk/get_rss.php?id=4_atom",
    "https://www.lietavskalucka.sk/get_rss.php?id=4_atom",
]
s = requests.Session()
s.headers.update({"User-Agent": "Mozilla/5.0 (compatible; LietavskaLuckaMonitor/1.0; +https://github.com/jankoprtiska-byte/lietavska-lucka-monitor)"})
results=[]
for url in URLS:
    item={"requested_url":url}
    try:
        with s.get(url, timeout=45, allow_redirects=True, stream=True) as r:
            first=next(r.iter_content(64), b"")
            item.update({
                "status_code":r.status_code,
                "final_url":r.url,
                "content_type":r.headers.get("Content-Type",""),
                "content_length":r.headers.get("Content-Length"),
                "first_bytes_hex":first[:16].hex(),
                "is_pdf":first.startswith(b"%PDF"),
                "is_xml":first.lstrip().startswith(b"<?xml") or b"<feed" in first.lower(),
                "is_hcaptcha":b"hcaptcha" in first.lower() or b"security verification" in first.lower(),
            })
    except Exception as e:
        item["error"]=repr(e)
    results.append(item)
out={"checked_at":datetime.now(timezone.utc).isoformat(),"results":results}
Path("host_alias_probe.json").write_text(json.dumps(out,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
print(json.dumps(out,ensure_ascii=False,indent=2))
