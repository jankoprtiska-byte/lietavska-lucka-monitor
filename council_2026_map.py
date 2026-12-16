import json, re
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlparse
from playwright.sync_api import sync_playwright

BASE = "https://www.lietavskalucka.sk"
ARCHIVE = f"{BASE}/zasadnutie/mid/191663/ma0/2026/.html"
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
        "scope": "Priamy rocny archiv zasadnuti obecneho zastupitelstva za rok 2026; zasadnutia a vsetky ich polozky/dokumenty.",
        "archive_url": ARCHIVE,
        "archive": None,
        "meetings": [],
        "errors": [],
        "complete": False
    }
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        try:
            archive = read_page(browser, ARCHIVE)
            report["archive"] = {
                "url": archive["url"], "status": archive["status"], "title": archive["title"],
                "year_heading_found": "Aktuálny rok 2026" in archive["text"] or "Aktualny rok 2026" in archive["text"],
                "challenge_detected": "hcaptcha" in (archive["title"] + " " + archive["text"]).lower() or "/verify" in archive["url"]
            }
            meeting_links = {}
            for link in archive["links"]:
                if not internal(link["url"]) or is_doc(link["url"]):
                    continue
                if re.search(r"2026-\d{2}-\d{2}-zasadnutie|/zasadanie/", urlparse(link["url"]).path) and "2026" in link["url"] + link["text"]:
                    meeting_links.setdefault(link["url"], link["text"])
            if not meeting_links:
                reason = "Stránka vrátila bezpečnostné overenie hCaptcha." if report["archive"]["challenge_detected"] else "Na ročnej archívnej stránke sa nenašli odkazy na zasadnutia 2026."
                report["errors"].append({"url": ARCHIVE, "error": reason})

            for meeting_url, meeting_label in meeting_links.items():
                try:
                    meeting_page = read_page(browser, meeting_url)
                    item_links = {}
                    direct_docs = [x for x in meeting_page["links"] if is_doc(x["url"])]
                    for link in meeting_page["links"]:
                        if internal(link["url"]) and "/zasadanie-polozka/" in urlparse(link["url"]).path:
                            item_links.setdefault(link["url"], link["text"])
                    meeting = {
                        "url": meeting_page["url"], "label": meeting_label,
                        "title": meeting_page["title"], "http_status": meeting_page["status"],
                        "text": meeting_page["text"][:15000],
                        "item_pages": [], "direct_documents": direct_docs, "errors": []
                    }
                    for item_url, item_label in item_links.items():
                        try:
                            item_page = read_page(browser, item_url)
                            docs = [x for x in item_page["links"] if is_doc(x["url"])]
                            meeting["item_pages"].append({
                                "url": item_page["url"], "label": item_label,
                                "title": item_page["title"], "http_status": item_page["status"],
                                "published_date": (re.search(r"Zverejnen[eé]\s*(?:dňa)?\s*(\d{1,2}\.\d{1,2}\.\d{4})", item_page["text"], re.I) or [None, None])[1],
                                "text": item_page["text"][:12000],
                                "documents": docs, "document_count": len(docs)
                            })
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
    report["failed_meeting_pages"] = sum(1 for x in report["meetings"] if x["http_status"] != 200)
    report["failed_item_pages"] = sum(len(x["errors"]) for x in report["meetings"])
    report["complete"] = bool(report["archive"] and report["archive"]["status"] == 200 and report["meeting_count"] > 0 and not report["errors"] and report["failed_meeting_pages"] == 0 and report["failed_item_pages"] == 0)
    (OUT / "council_2026_map.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    summary = {k: report[k] for k in ["complete", "archive", "meeting_count", "item_page_count", "document_link_count", "failed_meeting_pages", "failed_item_pages", "errors"]}
    summary["meetings"] = [{"title": x["title"], "url": x["url"], "items": x["item_page_count"], "documents": x["document_count"]} for x in report["meetings"]]
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    if not report["complete"]:
        raise SystemExit("Mapovanie zasadnuti 2026 nie je uplne; skontroluj report.")

if __name__ == "__main__":
    main()
