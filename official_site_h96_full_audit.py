#!/usr/bin/env python3
"""Full read-only H96 audit of official Lietavská Lúčka pages and file links.

Uses ordinary GET requests from the user's home runner. It never solves,
bypasses, clicks, or automates hCaptcha. Page inventory comes from the live
sitemap; the checked-in 17 Dec 2026 inventory is a fallback only.
"""
import json
import re
import time
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from html.parser import HTMLParser
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urljoin, urlparse
from urllib.request import Request, build_opener, HTTPCookieProcessor
from http.cookiejar import CookieJar

BASE = "https://www.lietavskalucka.sk"
SITEMAP = BASE + "/sitemap.xml"
FALLBACK = Path("data/official_site_page_inventory_2026-12-17.json")
OUT = Path("diagnostics/official_site_h96_full_audit.json")
UA = "Lietavska-Lucka-Public-Source-Audit/1.1 (+read-only; no CAPTCHA automation)"
opener = build_opener(HTTPCookieProcessor(CookieJar()))
FILE_EXTS = (".pdf", ".doc", ".docx", ".odt", ".xls", ".xlsx", ".rtf", ".zip")

class Links(HTMLParser):
    def __init__(self):
        super().__init__()
        self.items = []
    def handle_starttag(self, tag, attrs):
        if tag.lower() == "a":
            d = dict(attrs)
            if d.get("href"):
                self.items.append(d["href"])

def request(url, referer=None, limit=2_000_000, ranged=False):
    headers = {
        "User-Agent": UA,
        "Accept": "text/html,application/pdf,application/octet-stream,*/*",
        "Cache-Control": "no-cache",
    }
    if referer:
        headers["Referer"] = referer
    if ranged:
        headers["Range"] = "bytes=0-4095"
    try:
        req = Request(url, headers=headers)
        with opener.open(req, timeout=30) as r:
            body = r.read(limit)
            return {"status": r.status, "final_url": r.geturl(),
                    "content_type": r.headers.get("Content-Type", ""),
                    "bytes": len(body), "body": body}
    except HTTPError as e:
        body = e.read(min(limit, 500_000))
        return {"status": e.code, "final_url": e.geturl(),
                "content_type": e.headers.get("Content-Type", ""),
                "bytes": len(body), "body": body, "error": str(e)}
    except (URLError, TimeoutError, OSError) as e:
        return {"status": None, "final_url": url, "content_type": "",
                "bytes": 0, "body": b"", "error": str(e)}

def captcha(x):
    low = x["body"][:500_000].lower()
    return ("/verify" in (x.get("final_url") or "").lower()
            or b"hcaptcha" in low or b"security verification" in low)

def page_inventory():
    r = request(SITEMAP, limit=8_000_000)
    if r["status"] == 200 and not captcha(r):
        try:
            root = ET.fromstring(r["body"])
            urls = [e.text.strip() for e in root.findall(".//{*}loc") if e.text and e.text.strip()]
            if urls:
                return sorted(set(u for u in urls if urlparse(u).hostname == "www.lietavskalucka.sk")), "live_sitemap", r
        except ET.ParseError:
            pass
    data = json.loads(FALLBACK.read_text(encoding="utf-8"))
    urls = data.get("accessible_page_urls", []) + data.get("challenged_page_urls", [])
    return sorted(set(urls)), "checked_in_2026-12-17_inventory_fallback", r

def main():
    urls, inventory_source, sitemap_result = page_inventory()
    page_results, files = [], {}
    for i, url in enumerate(urls, 1):
        x = request(url, limit=2_000_000)
        is_cap = captcha(x)
        if is_cap:
            state = "hcaptcha"
        elif x["status"] == 200 and "html" in x["content_type"].lower():
            state = "html_ok"
        elif x["status"] == 200:
            state = "http_200_non_html"
        else:
            state = "http_or_network_error"
        parser = Links()
        if state == "html_ok":
            parser.feed(x["body"].decode("utf-8", "replace"))
            for href in parser.items:
                absolute = urljoin(url, href)
                parsed = urlparse(absolute)
                if parsed.hostname != "www.lietavskalucka.sk":
                    continue
                path = parsed.path.lower()
                if "download_file_f.php" in path or path.endswith(FILE_EXTS):
                    files.setdefault(absolute, url)
        page_results.append({
            "url": url, "status": x["status"], "final_url": x["final_url"],
            "content_type": x["content_type"], "bytes": x["bytes"],
            "result": state, "links_found": len(parser.items),
        })
        print(f"PAGE {i}/{len(urls)} {state} {url}", flush=True)
        time.sleep(0.12)

    file_results = []
    for i, (url, referer) in enumerate(sorted(files.items()), 1):
        x = request(url, referer=referer, limit=2_000_000, ranged=True)
        is_cap = captcha(x)
        lowpath = urlparse(url).path.lower()
        if is_cap:
            state = "hcaptcha"
        elif x["status"] in (200, 206) and (x["body"].startswith(b"%PDF-") or lowpath.endswith(".pdf")):
            state = "pdf_ok" if x["body"].startswith(b"%PDF-") else "pdf_signature_missing"
        elif x["status"] in (200, 206):
            state = "file_ok"
        else:
            state = "http_or_network_error"
        file_results.append({
            "url": url, "referer_page": referer, "status": x["status"],
            "final_url": x["final_url"], "content_type": x["content_type"],
            "bytes_read": x["bytes"], "result": state,
        })
        print(f"FILE {i}/{len(files)} {state} {url}", flush=True)
        time.sleep(0.12)

    report = {
        "checked_at_utc": datetime.now(timezone.utc).isoformat(),
        "runner": "H96 Max X3 home runner",
        "method": "ordinary read-only HTTP GET; file checks use Range where supported; no CAPTCHA interaction or bypass",
        "inventory_source": inventory_source,
        "sitemap_test": {k: sitemap_result.get(k) for k in ("status", "final_url", "content_type", "bytes")},
        "pages_tested": len(page_results),
        "pages_html_ok": sum(x["result"] == "html_ok" for x in page_results),
        "pages_hcaptcha": sum(x["result"] == "hcaptcha" for x in page_results),
        "pages_other": sum(x["result"] not in ("html_ok", "hcaptcha") for x in page_results),
        "unique_same_host_file_links": len(file_results),
        "files_ok": sum(x["result"] in ("pdf_ok", "file_ok") for x in file_results),
        "files_pdf_ok": sum(x["result"] == "pdf_ok" for x in file_results),
        "files_hcaptcha": sum(x["result"] == "hcaptcha" for x in file_results),
        "complete": bool(page_results) and all(x["result"] == "html_ok" for x in page_results)
                    and all(x["result"] in ("pdf_ok", "file_ok") for x in file_results),
        "pages": page_results,
        "files": file_results,
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({k: report[k] for k in (
        "inventory_source", "pages_tested", "pages_html_ok", "pages_hcaptcha",
        "pages_other", "unique_same_host_file_links", "files_ok",
        "files_pdf_ok", "files_hcaptcha", "complete"
    )}, ensure_ascii=False), flush=True)
    if not page_results or report["pages_html_ok"] == 0:
        raise SystemExit(2)

if __name__ == "__main__":
    main()
