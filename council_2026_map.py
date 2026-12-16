import json, re
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlparse
from playwright.sync_api import sync_playwright

BASE = "https://www.lietavskalucka.sk"
ARCHIVE = f"{BASE}/zasadnutie/mid/191663/ma0/2026/.html"
# Priame adresy ôsmich zasadnutí overené v oficiálnom ročnom archíve.
MEETINGS_2026 = [
    ("14.12.2026", f"{BASE}/2026-12-14-zasadnutie/mid/191663/ma0/2026/.html"),
    ("17.11.2026", f"{BASE}/2026-11-17-zasadnutie/mid/191663/ma0/2026/.html"),
    ("12.10.2026", f"{BASE}/2026-10-12-zasadnutie/mid/191663/ma0/2026/.html"),
    ("7.9.2026", f"{BASE}/2026-09-07-zasadnutie/mid/191663/ma0/2026/.html"),
    ("29.6.2026", f"{BASE}/2026-06-29-zasadnutie/mid/191663/ma0/2026/.html"),
    ("27.4.2026", f"{BASE}/2026-04-27-zasadnutie/mid/191663/ma0/2026/.html"),
    ("13.4.2026", f"{BASE}/2026-04-13-zasadnutie/mid/191663/ma0/2026/.html"),
    ("9.2.2026", f"{BASE}/2026-02-09-zasadnutie/mid/191663/ma0/2026/.html"),
]
OUT = Path("diagnostics")
OUT.mkdir(exist_ok=True)
DOC_EXT = (".pdf",".doc",".docx",".xls",".xlsx",".ppt",".pptx",".odt",".ods",".rtf",".zip",".jpg",".jpeg",".png",".tif",".tiff")

def clean(s):
    return re.sub(r"\s+", " ", s or "").strip()

def internal(url):
    return urlparse(url).netloc.lower().endswith("lietavskalucka.sk")

def is_doc(url):
    path = urlparse(url).path.lower()
    return path.endswith(DOC_EXT) or "download_file" in path or "download" in path

def read_page(browser, url):
    page = browser.new_page()
    try:
        response = page.goto(url, wait_until="domcontentloaded", timeout=60000)
        page.wait_for_timeout(400)
        links = page.locator("a[href]").evaluate_all("""els => els.map(a => ({
            text: (a.innerText || a.getAttribute('aria-label') || '').trim(),
            url: a.href
        }))""")
        return {
            "url": page.url,
            "status": response.status if response else None,
            "title": clean(page.title()),
            "text": clean(page.locator("body").inner_text(timeout=15000)),
            "links": [{"text": clean(x["text"]), "url": x["url"]} for x in links if x.get("url")]
        }
    finally:
        page.close()

def main():
    report = {
        "checked_at_utc": datetime.now(timezone.utc).isoformat(),
        "year": 2026,
        "scope": "Priame stranky vsetkych 8 zasadnuti 2026; kazda polozka a pripojene dokumenty.",
        "archive_source": {"url": ARCHIVE, "meeting_urls_seeded": len(MEETINGS_2026), "note": "Zoznam datumov a zasadnuti bol overeny v oficialnom ročnom archive; automatizacia uz nemusi nacitat archivnu landing page."},
        "meetings": [],
        "errors": [],
        "complete": False
    }
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        try:
            for meeting_label, meeting_url in MEETINGS_2026:
                try:
                    meeting_page = read_page(browser, meeting_url)
                    challenge = "hcaptcha" in (meeting_page["title"] + " " + meeting_page["text"]).lower() or "/verify" in meeting_page["url"]
                    item_links = {}
                    direct_docs = [x for x in meeting_page["links"] if is_doc(x["url"])]
                    for link in meeting_page["links"]:
                        if internal(link["url"]) and "/zasadanie-polozka/" in urlparse(link["url"]).path:
                            item_links.setdefault(link["url"], link["text"])
                    meeting = {
                        "url": meeting_page["url"], "label": meeting_label,
                        "title": meeting_page["title"], "http_status": meeting_page["status"],
                        "challenge_detected": challenge,
                        "text": meeting_page["text"][:15000],
                        "item_pages": [], "direct_documents": direct_docs, "errors": []
                    }
                    if challenge:
                        meeting["errors"].append({"url": meeting_url, "error": "Stranka vratila bezpecnostne overenie hCaptcha."})
                    elif meeting_page["status"] != 200:
                        meeting["errors"].append({"url": meeting_url, "error": f"HTTP status {meeting_page['status']}"})
                    elif not item_links and not direct_docs:
                        meeting["errors"].append({"url": meeting_url, "error": "Na stranke zasadnutia sa nenasli polozky ani dokumenty."})
                    for item_url, item_label in item_links.items():
                        try:
                            item_page = read_page(browser, item_url)
                            item_challenge = "hcaptcha" in (item_page["title"] + " " + item_page["text"]).lower() or "/verify" in item_page["url"]
                            docs = [x for x in item_page["links"] if is_doc(x["url"])]
                            item = {
                                "url": item_page["url"], "label": item_label,
                                "title": item_page["title"], "http_status": item_page["status"],
                                "challenge_detected": item_challenge,
                                "published_date": (re.search(r"Zverejnen[eé]\\s*(?:dňa)?\\s*(\\d{1,2}\\.\\d{1,2}\\.\\d{4})", item_page["text"], re.I) or [None, None])[1],
                                "text": item_page["text"][:12000],
                                "documents": docs, "document_count": len(docs)
                            }
                            if item_challenge or item_page["status"] != 200:
                                meeting["errors"].append({"url": item_url, "error": "hCaptcha" if item_challenge else f"HTTP status {item_page['status']}"})
                            meeting["item_pages"].append(item)
                        except Exception as exc:
                            meeting["errors"].append({"url": item_url, "error": str(exc)})
                    meeting["document_count"] = len(direct_docs) + sum(x["document_count"] for x in meeting["item_pages"])
                    meeting["item_page_count"] = len(meeting["item_pages"])
                    report["meetings"].append(meeting)
                except Exception as exc:
                    report["errors"].append({"url": meeting_url, "error": str(exc)})
        finally:
            browser.close()

    report["meeting_count"] = len(report["meetings"])
    report["item_page_count"] = sum(x["item_page_count"] for x in report["meetings"])
    report["document_link_count"] = sum(x["document_count"] for x in report["meetings"])
    report["failed_meeting_pages"] = sum(1 for x in report["meetings"] if x["http_status"] != 200 or x["challenge_detected"])
    report["failed_item_pages"] = sum(len(x["errors"]) for x in report["meetings"])
    report["missing_meeting_dates"] = [label for label, url in MEETINGS_2026 if not any(m["label"] == label for m in report["meetings"])]
    report["complete"] = (
        report["meeting_count"] == len(MEETINGS_2026)
        and not report["missing_meeting_dates"]
        and not report["errors"]
        and report["failed_meeting_pages"] == 0
        and report["failed_item_pages"] == 0
        and all(m["item_page_count"] > 0 for m in report["meetings"])
    )
    (OUT / "council_2026_map.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    summary = {k: report[k] for k in ["complete", "meeting_count", "item_page_count", "document_link_count", "failed_meeting_pages", "failed_item_pages", "missing_meeting_dates", "errors"]}
    summary["meetings"] = [{"date": x["label"], "title": x["title"], "items": x["item_page_count"], "documents": x["document_count"], "errors": x["errors"]} for x in report["meetings"]]
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    if not report["complete"]:
        raise SystemExit("Mapovanie zasadnuti 2026 nie je uplne; skontroluj report.")

if __name__ == "__main__":
    main()
