#!/usr/bin/env python3
"""Browser-based PDF download probe for the 2026-12-14 council meeting."""
import json
from pathlib import Path
from playwright.sync_api import sync_playwright
import fitz

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "diagnostics" / "council_browser_download_test.json"
PDF_DIR = ROOT / "diagnostics" / "council_browser_pdfs"
PDF_DIR.mkdir(parents=True, exist_ok=True)
OUT.parent.mkdir(parents=True, exist_ok=True)

ITEMS = [
    {
        "type": "pozvanka",
        "page": "https://www.lietavskalucka.sk/zasadanie-polozka/mestske-zastupitelstvo-pozvanka-na-ii--zasadnutie-poslancov-oz-187209-0.html",
        "expected_pages": 2,
    },
    {
        "type": "uznesenia",
        "page": "https://www.lietavskalucka.sk/zasadanie-polozka/mestska-rada-uznesenia-z-ii--zasadnutia-oz-187390-0.html",
        "expected_pages": 16,
    },
    {
        "type": "dochadzka",
        "page": "https://www.lietavskalucka.sk/zasadanie-polozka/snem-apums--187392-0.html",
        "expected_pages": 1,
    },
]

def main():
    results = []
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        context = browser.new_context(accept_downloads=True)
        page = context.new_page()
        for item in ITEMS:
            record = {"type": item["type"], "item_page": item["page"]}
            try:
                nav = page.goto(item["page"], wait_until="domcontentloaded", timeout=60000)
                record["item_page_status"] = nav.status if nav else None
                link = page.locator('a[href*="download_file_f.php"]').first
                if link.count() == 0:
                    record["status"] = "no_pdf_link_on_item_page"
                    record["page_title"] = page.title()
                    record["page_url"] = page.url
                    record["body_start"] = (page.locator("body").inner_text(timeout=10000) or "")[:500]
                    results.append(record)
                    continue
                record["link_text"] = (link.inner_text() or "").strip()
                record["link_href"] = await_href = link.get_attribute("href")
                try:
                    with context.expect_event(
                        "response",
                        predicate=lambda response: "download_file_f.php" in response.url or "/verify" in response.url,
                        timeout=60000,
                    ) as response_info:
                        link.click(timeout=30000)
                    response = response_info.value
                    body = response.body()
                    record["response_status"] = response.status
                    record["response_url"] = response.url
                    record["content_type"] = response.headers.get("content-type")
                    record["bytes"] = len(body)
                    if body.startswith(b"%PDF-"):
                        filename = f"2026-12-14_{item['type']}.pdf"
                        target = PDF_DIR / filename
                        target.write_bytes(body)
                        pdf = fitz.open(stream=body, filetype="pdf")
                        record["status"] = "pdf_downloaded"
                        record["filename"] = filename
                        record["page_count"] = len(pdf)
                        record["expected_page_count"] = item["expected_pages"]
                        record["page_count_matches"] = len(pdf) == item["expected_pages"]
                        record["embedded_text_chars"] = sum(len(p.get_text("text")) for p in pdf)
                        record["pdf_signature"] = body[:8].decode("ascii", errors="replace")
                    else:
                        record["status"] = "not_pdf"
                        record["body_start"] = body[:700].decode("utf-8", errors="replace")
                except Exception as exc:
                    record["status"] = "browser_click_failed"
                    record["error"] = repr(exc)
                    record["page_url_after_click"] = page.url
                    try:
                        record["page_text_after_click"] = (page.locator("body").inner_text(timeout=5000) or "")[:500]
                    except Exception:
                        pass
            except Exception as exc:
                record["status"] = "item_page_failed"
                record["error"] = repr(exc)
            results.append(record)
            print(json.dumps(record, ensure_ascii=False), flush=True)
        browser.close()

    summary = {
        "meeting_date": "2026-12-14",
        "method": "Playwright Chromium opens official item pages and clicks their PDF links",
        "tested": len(results),
        "downloaded_pdfs": sum(r.get("status") == "pdf_downloaded" for r in results),
        "all_page_counts_match": all(r.get("page_count_matches") for r in results if r.get("status") == "pdf_downloaded"),
        "results": results,
    }
    OUT.write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print("SUMMARY " + json.dumps({k:v for k,v in summary.items() if k != "results"}, ensure_ascii=False), flush=True)
    if summary["downloaded_pdfs"] != len(ITEMS) or not summary["all_page_counts_match"]:
        raise SystemExit(2)

if __name__ == "__main__":
    main()

# Trigger browser-based PDF download probe.
