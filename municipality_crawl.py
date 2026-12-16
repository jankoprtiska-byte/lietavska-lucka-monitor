import json
import re
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urljoin, urlparse, parse_qs

from playwright.sync_api import sync_playwright

OUT = Path("diagnostics")
OUT.mkdir(exist_ok=True)

BASE = "https://lietavskalucka.esmao.sk"
LISTINGS = [
    {
        "name": "aktuality",
        "url": f"{BASE}/cms/novinky/zoznam?CompanyOwnerID=1323",
        "detail_pattern": re.compile(r"/cms/news/\d+"),
    },
    {
        "name": "uradna_tabula",
        "url": f"{BASE}/edem/uradna-tabula/zoznam",
        "detail_pattern": re.compile(r"/edem/noticeboard/notice/\d+"),
    },
]
DOCUMENT_EXTENSIONS = (
    ".pdf", ".doc", ".docx", ".xls", ".xlsx", ".ppt", ".pptx",
    ".odt", ".ods", ".rtf", ".zip", ".jpg", ".jpeg", ".png", ".tif", ".tiff"
)

def clean(value):
    return re.sub(r"\s+", " ", value or "").strip()

def is_document(url):
    path = urlparse(url).path.lower()
    return (
        path.endswith(DOCUMENT_EXTENSIONS)
        or "download.dat" in url.lower()
        or "/download" in path.lower()
    )

def absolute_links(page, current_url):
    raw = page.locator("a[href]").evaluate_all("""els => els.map(a => ({
        text: (a.innerText || a.getAttribute('aria-label') || '').trim(),
        href: a.href
    }))""")
    result = []
    seen = set()
    for item in raw:
        href = urljoin(current_url, item.get("href", "").strip())
        if not href or href in seen:
            continue
        seen.add(href)
        result.append({"text": clean(item.get("text")), "url": href})
    return result

def crawl_listing(browser, listing):
    queue = [listing["url"]]
    visited_pages = set()
    details = {}
    page_errors = []
    page_summaries = []

    while queue and len(visited_pages) < 100:
        url = queue.pop(0)
        if url in visited_pages:
            continue
        visited_pages.add(url)
        page = browser.new_page()
        try:
            response = page.goto(url, wait_until="domcontentloaded", timeout=60000)
            if not response or not response.ok:
                raise RuntimeError(f"HTTP {response.status if response else 'no response'}")
            page.wait_for_timeout(700)
            links = absolute_links(page, page.url)
            title = clean(page.title())
            page_summaries.append({
                "url": page.url,
                "title": title,
                "http_status": response.status,
                "link_count": len(links),
            })

            for link in links:
                parsed = urlparse(link["url"])
                if listing["detail_pattern"].search(parsed.path):
                    key = link["url"].split("#", 1)[0]
                    if key not in details:
                        details[key] = {
                            "url": key,
                            "list_title": link["text"],
                            "section": listing["name"],
                        }

                # Follow pagination links belonging to this listing path.
                if parsed.netloc == urlparse(BASE).netloc:
                    base_path = urlparse(listing["url"]).path
                    if parsed.path == base_path and "page" in parse_qs(parsed.query):
                        if link["url"] not in visited_pages and link["url"] not in queue:
                            queue.append(link["url"])

            # The news archive may expose a next-page link under a different
            # route/query format; all links matching its own path are followed.
            for link in links:
                parsed = urlparse(link["url"])
                if (
                    parsed.netloc == urlparse(BASE).netloc
                    and parsed.path == urlparse(listing["url"]).path
                    and link["url"] not in visited_pages
                    and link["url"] not in queue
                    and ("page=" in parsed.query or "Page=" in parsed.query)
                ):
                    queue.append(link["url"])

        except Exception as exc:
            page_errors.append({"url": url, "error": f"{type(exc).__name__}: {exc}"})
        finally:
            page.close()

    if queue:
        page_errors.append({
            "url": listing["url"],
            "error": "Dosiahnutý bezpečnostný limit 100 strán; zoznam nemusí byť úplný."
        })

    return list(details.values()), page_summaries, page_errors

def crawl_detail(browser, item):
    page = browser.new_page()
    result = {
        **item,
        "success": False,
        "title": None,
        "published_date": None,
        "updated_date": None,
        "body_text": "",
        "attachments": [],
        "all_links": [],
        "errors": [],
    }
    try:
        response = page.goto(item["url"], wait_until="domcontentloaded", timeout=60000)
        if not response or not response.ok:
            raise RuntimeError(f"HTTP {response.status if response else 'no response'}")
        page.wait_for_timeout(500)
        result["final_url"] = page.url
        result["http_status"] = response.status
        result["title"] = clean(page.locator("h1").first.inner_text(timeout=10000)) if page.locator("h1").count() else clean(page.title())
        result["body_text"] = clean(page.locator("body").inner_text(timeout=15000))
        result["all_links"] = absolute_links(page, page.url)
        result["attachments"] = [
            link for link in result["all_links"] if is_document(link["url"])
        ]

        published = re.search(r"Zverejnen[eé]:\s*(\d{1,2}\.\d{1,2}\.\d{4})", result["body_text"], re.I)
        updated = re.search(r"Aktualizovan[eé]:\s*(\d{1,2}\.\d{1,2}\.\d{4})", result["body_text"], re.I)
        result["published_date"] = published.group(1) if published else None
        result["updated_date"] = updated.group(1) if updated else None
        result["success"] = bool(result["title"] and result["body_text"])
    except Exception as exc:
        result["errors"].append(f"{type(exc).__name__}: {exc}")
    finally:
        page.close()
    return result

def main():
    report = {
        "schema_version": 1,
        "checked_at_utc": datetime.now(timezone.utc).isoformat(),
        "scope": "Obec Lietavská Lúčka – archív aktualít a úradná tabuľa",
        "complete": False,
        "listings": [],
        "items": [],
        "errors": [],
        "note": "Toto je diagnostický zber metadát a odkazov. Baseline ani denný plánovač sa nevytvárajú.",
    }

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        for listing in LISTINGS:
            details, pages, errors = crawl_listing(browser, listing)
            report["listings"].append({
                "name": listing["name"],
                "start_url": listing["url"],
                "pages": pages,
                "detail_count": len(details),
                "errors": errors,
            })
            report["errors"].extend(
                [{"section": listing["name"], **error} for error in errors]
            )
            for detail in details:
                report["items"].append(crawl_detail(browser, detail))
        browser.close()

    all_details_ok = all(item["success"] for item in report["items"])
    report["complete"] = (
        len(report["items"]) > 0
        and all_details_ok
        and not report["errors"]
        and all(len(section["pages"]) > 0 for section in report["listings"])
    )

    (OUT / "municipality_discovery.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    summary = {
        "complete": report["complete"],
        "sections": [
            {
                "name": section["name"],
                "pages_crawled": len(section["pages"]),
                "detail_items": section["detail_count"],
                "errors": len(section["errors"]),
            }
            for section in report["listings"]
        ],
        "details_successful": sum(1 for item in report["items"] if item["success"]),
        "details_failed": sum(1 for item in report["items"] if not item["success"]),
        "attachments_found": sum(len(item["attachments"]) for item in report["items"]),
        "items_with_attachments": sum(1 for item in report["items"] if item["attachments"]),
        "errors": report["errors"],
    }
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    if not report["complete"]:
        raise SystemExit("Zber nie je úplný. Pozri artifact municipality-discovery.")

if __name__ == "__main__":
    main()
