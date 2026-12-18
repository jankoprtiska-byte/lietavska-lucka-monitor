#!/usr/bin/env python3
"""Read-only public access probe for the official Lietavská Lúčka website.

Runs from the H96 home runner to distinguish network/IP-specific hCaptcha
challenges from pages and attachments that are publicly retrievable there.
It does not solve, bypass, click, or interact with hCaptcha.
"""
import json
import re
import time
from datetime import datetime, timezone
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

BASE = "https://www.lietavskalucka.sk"
OUT = Path("diagnostics/official_site_h96_access_probe.json")
UA = "Lietavska-Lucka-Public-Source-Audit/1.0 (read-only; public municipal documents)"
PAGES = [
    ("homepage", f"{BASE}/"),
    ("oznamy", f"{BASE}/oznamy-0.html"),
    ("uradna_tabula", f"{BASE}/uradna-tabula-0.html"),
    ("zasadnutia", f"{BASE}/zasadnutie.html"),
    ("poslanci", f"{BASE}/poslanci.html"),
    ("komisie", f"{BASE}/komisie.html"),
    ("dokumenty", f"{BASE}/dokumenty-0.html"),
    ("dokumenty_obce", f"{BASE}/dokumenty-obce.html"),
    ("rozpocet", f"{BASE}/rozpocet-obce.html"),
    ("zmluvy", f"{BASE}/zmluvy.html"),
    ("faktury", f"{BASE}/faktury.html"),
    ("objednavky", f"{BASE}/objednavky.html"),
    ("spravodaj", f"{BASE}/spravodaj-obce.html"),
    ("ochrana_ovzdusia", f"{BASE}/ochrana-ovzdusia.html"),
]
FILES = [
    ("noticeboard_pdf_2517054", f"{BASE}/download_file_f.php?id=2517054"),
    ("noticeboard_pdf_2517053", f"{BASE}/download_file_f.php?id=2517053"),
    ("council_invitation_pdf_2513359", f"{BASE}/download_file_f.php?id=2513359"),
]

def fetch(url):
    req = Request(url, headers={
        "User-Agent": UA,
        "Accept": "text/html,application/pdf,application/octet-stream,*/*",
        "Cache-Control": "no-cache",
    })
    try:
        with urlopen(req, timeout=45) as r:
            body = r.read(12_000_000)
            final = r.geturl()
            ctype = r.headers.get("Content-Type", "")
            status = r.status
    except HTTPError as e:
        body, final, ctype, status = e.read(500_000), e.geturl(), e.headers.get("Content-Type", ""), e.code
    except (URLError, TimeoutError, OSError) as e:
        return {"url": url, "status": None, "final_url": None, "content_type": None,
                "bytes": 0, "result": "network_error", "error": str(e)}

    low = body[:500_000].lower()
    is_captcha = (b"hcaptcha" in low or b"security verification" in low
                  or "/verify" in final.lower())
    if is_captcha:
        result = "hcaptcha"
    elif status != 200:
        result = "http_error"
    elif "pdf" in ctype.lower() and body.startswith(b"%PDF-"):
        result = "pdf_ok"
    elif "pdf" in ctype.lower() or body.startswith(b"%PDF-"):
        result = "pdf_suspect"
    elif "html" in ctype.lower() and len(body) > 500:
        result = "html_ok"
    else:
        result = "other"
    return {
        "url": url, "status": status, "final_url": final, "content_type": ctype,
        "bytes": len(body), "result": result,
        "title": (re.search(rb"<title[^>]*>(.*?)</title>", body[:200_000], re.I | re.S)
                  .group(1).decode("utf-8", "replace").strip()[:180]
                  if re.search(rb"<title[^>]*>(.*?)</title>", body[:200_000], re.I | re.S) else None),
    }

def main():
    results = []
    for name, url in PAGES + FILES:
        item = fetch(url)
        item["name"] = name
        results.append(item)
        print(f"{name}: {item['result']} HTTP={item['status']} bytes={item['bytes']}", flush=True)
        time.sleep(0.35)
    page_results = [x for x in results if x["name"] in dict(PAGES)]
    file_results = [x for x in results if x["name"] in dict(FILES)]
    report = {
        "checked_at_utc": datetime.now(timezone.utc).isoformat(),
        "runner": "H96 Max X3 home runner",
        "method": "ordinary read-only HTTP GET with a standard User-Agent; no CAPTCHA interaction or bypass",
        "pages_tested": len(page_results),
        "pages_html_ok": sum(x["result"] == "html_ok" for x in page_results),
        "pages_hcaptcha": sum(x["result"] == "hcaptcha" for x in page_results),
        "files_tested": len(file_results),
        "files_pdf_ok": sum(x["result"] == "pdf_ok" for x in file_results),
        "files_hcaptcha": sum(x["result"] == "hcaptcha" for x in file_results),
        "complete": all(x["result"] in ("html_ok", "pdf_ok") for x in results),
        "results": results,
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({k: report[k] for k in (
        "pages_tested", "pages_html_ok", "pages_hcaptcha", "files_tested",
        "files_pdf_ok", "files_hcaptcha", "complete"
    )}, ensure_ascii=False), flush=True)

if __name__ == "__main__":
    main()
