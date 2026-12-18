#!/usr/bin/env python3
"""Read-only access probe for the 2026 council PDF archive from the H96 home runner.

Does not solve, bypass, or interact with CAPTCHA. It records whether the official
meeting item page and its linked PDF are normally accessible from the home network.
"""
import json
import re
import time
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request, build_opener, HTTPCookieProcessor
from http.cookiejar import CookieJar

ROOT = Path(__file__).resolve().parent
MANIFEST = ROOT / "data/council_2026_seed.json"
OUT = ROOT / "diagnostics/council_h96_access_probe.json"
UA = "Lietavska-Lucka-Council-Archive-Probe/1.0 (+read-only; no CAPTCHA automation)"
opener = build_opener(HTTPCookieProcessor(CookieJar()))

def request(url, referer=None):
    headers = {"User-Agent": UA, "Accept": "application/pdf,text/html,*/*"}
    if referer:
        headers["Referer"] = referer
    req = Request(url, headers=headers)
    try:
        with opener.open(req, timeout=35) as r:
            body = r.read(2_000_000)
            return {
                "status": r.status, "final_url": r.geturl(),
                "content_type": r.headers.get("Content-Type", ""),
                "bytes_read": len(body), "pdf_signature": body.startswith(b"%PDF-"),
                "hcaptcha": b"hcaptcha" in body[:200000].lower() or "/verify" in r.geturl().lower(),
            }
    except HTTPError as e:
        body = e.read(200000)
        return {
            "status": e.code, "final_url": e.geturl(),
            "content_type": e.headers.get("Content-Type", ""),
            "bytes_read": len(body), "pdf_signature": body.startswith(b"%PDF-"),
            "hcaptcha": b"hcaptcha" in body.lower() or "/verify" in e.geturl().lower(),
            "error": str(e),
        }
    except (URLError, TimeoutError, OSError) as e:
        return {"status": None, "final_url": url, "content_type": "", "bytes_read": 0,
                "pdf_signature": False, "hcaptcha": False, "error": str(e)}

def main():
    data = json.loads(MANIFEST.read_text(encoding="utf-8"))
    results = []
    for meeting in data["meetings"]:
        for item in meeting["items"]:
            page_url, pdf_url = item.get("item_page"), item.get("url")
            page = request(page_url) if page_url else {"error": "missing_item_page", "hcaptcha": False}
            if page.get("hcaptcha"):
                pdf = {"status": None, "final_url": pdf_url, "content_type": "",
                       "bytes_read": 0, "pdf_signature": False, "hcaptcha": True,
                       "skipped": "item_page_requires_hcaptcha"}
            elif pdf_url:
                pdf = request(pdf_url, referer=page_url)
            else:
                pdf = {"error": "missing_pdf_url", "pdf_signature": False, "hcaptcha": False}
            results.append({
                "meeting_date": meeting["date"], "document_type": item["type"],
                "filename": item.get("filename"), "item_page": page_url, "pdf_url": pdf_url,
                "item_page_result": page, "pdf_result": pdf,
                "accessible_pdf": bool(pdf.get("pdf_signature")),
            })
            print(f"{meeting['date']} {item['type']}: "
                  f"page_hcaptcha={page.get('hcaptcha', False)} "
                  f"pdf={pdf.get('status')} pdf_ok={pdf.get('pdf_signature', False)} "
                  f"pdf_hcaptcha={pdf.get('hcaptcha', False)}", flush=True)
            time.sleep(0.5)
    accessible = sum(x["accessible_pdf"] for x in results)
    report = {
        "checked_at_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "runner": "H96 Max X3 home runner",
        "scope": "Read-only access test of official item pages and PDFs; no CAPTCHA interaction.",
        "expected_documents": len(results), "accessible_pdf_documents": accessible,
        "blocked_or_unavailable_documents": len(results) - accessible,
        "complete": accessible == len(results), "documents": results,
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({k:v for k,v in report.items() if k != "documents"}, ensure_ascii=False, indent=2))
    if accessible == 0:
        raise SystemExit(2)
    if accessible != len(results):
        raise SystemExit(1)

if __name__ == "__main__":
    main()
