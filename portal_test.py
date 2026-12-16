import json
import re
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urljoin, urlparse

from playwright.sync_api import sync_playwright

OUT = Path("diagnostics")
OUT.mkdir(exist_ok=True)

TARGETS = [
    {
        "name": "obecne_novinky",
        "url": "https://lietavskalucka.esmao.sk/cms/novinky",
    },
    {
        "name": "uradna_tabula",
        "url": "https://lietavskalucka.esmao.sk/edem/uradna-tabula/zoznam",
    },
    {
        "name": "zilinsky_samospravny_kraj",
        "url": "https://zilinskazupa.sk/",
    },
]

def is_document_link(url: str) -> bool:
    value = url.lower().split("?", 1)[0]
    return bool(
        re.search(r"\.(pdf|docx?|xlsx?|pptx?|odt|ods|rtf|zip)$", value)
        or "download.dat" in url.lower()
        or "/download" in url.lower()
    )

def main():
    report = {
        "checked_at_utc": datetime.now(timezone.utc).isoformat(),
        "targets": [],
        "overall_success": True,
    }

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        context = browser.new_context(
            locale="sk-SK",
            timezone_id="Europe/Bratislava",
            ignore_https_errors=False,
        )

        for target in TARGETS:
            item = {
                "name": target["name"],
                "requested_url": target["url"],
                "success": False,
                "links": [],
                "document_links": [],
                "errors": [],
            }
            page = context.new_page()

            try:
                response = page.goto(
                    target["url"],
                    wait_until="domcontentloaded",
                    timeout=60000,
                )
                try:
                    page.wait_for_load_state("networkidle", timeout=15000)
                except Exception:
                    item["errors"].append(
                        "Stránka nedosiahla networkidle v limite; pokračujem po DOM."
                    )

                page.wait_for_timeout(2500)

                item["http_status"] = response.status if response else None
                item["final_url"] = page.url
                item["title"] = page.title()
                item["page_text_preview"] = re.sub(
                    r"\s+", " ", page.locator("body").inner_text(timeout=15000)
                )[:3000]

                links = page.locator("a[href]").evaluate_all(
                    """els => els.map(a => ({
                        text: (a.innerText || a.getAttribute('aria-label') || '').trim(),
                        href: a.href
                    }))"""
                )

                unique = {}
                for link in links:
                    href = link.get("href", "").strip()
                    if not href:
                        continue
                    unique[href] = {
                        "text": re.sub(r"\s+", " ", link.get("text", "")).strip()[:300],
                        "url": href,
                    }

                item["links"] = list(unique.values())
                item["document_links"] = [
                    link for link in item["links"] if is_document_link(link["url"])
                ]

                safe_name = target["name"]
                (OUT / f"{safe_name}.html").write_text(
                    page.content(), encoding="utf-8"
                )
                page.screenshot(
                    path=str(OUT / f"{safe_name}.png"),
                    full_page=True,
                )

                item["success"] = bool(
                    response
                    and response.ok
                    and item["title"]
                    and len(item["links"]) > 0
                )
                if not response:
                    item["errors"].append("Navigácia nevrátila HTTP odpoveď.")
                elif not response.ok:
                    item["errors"].append(f"HTTP status {response.status}.")
                if not item["links"]:
                    item["errors"].append("Na stránke sa nenašli odkazy.")

            except Exception as exc:
                item["errors"].append(f"{type(exc).__name__}: {exc}")
                try:
                    page.screenshot(
                        path=str(OUT / f"{target['name']}_error.png"),
                        full_page=True,
                    )
                except Exception:
                    pass
            finally:
                page.close()

            if not item["success"]:
                report["overall_success"] = False
            report["targets"].append(item)

        browser.close()

    (OUT / "report.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )

    print(json.dumps(
        {
            "overall_success": report["overall_success"],
            "targets": [
                {
                    "name": t["name"],
                    "success": t["success"],
                    "http_status": t.get("http_status"),
                    "title": t.get("title"),
                    "links": len(t["links"]),
                    "documents": len(t["document_links"]),
                    "errors": t["errors"],
                }
                for t in report["targets"]
            ],
        },
        ensure_ascii=False,
        indent=2,
    ))

    if not report["overall_success"]:
        raise SystemExit("Diagnostika neprešla úplne; pozri artifact portal-diagnostics.")

if __name__ == "__main__":
    main()
