import json
import re
from datetime import datetime, timezone
from pathlib import Path
import socket
from urllib.request import Request, urlopen
from urllib.error import URLError, HTTPError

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
        "url": "https://www.zilinskazupa.sk/",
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
            response = None

            # Probe both host variants. Prefer www, but fall back to the
            # bare domain if only that endpoint is reachable.
            if target["name"] == "zilinsky_samospravny_kraj":
                host_probes = []
                selected_url = None
                for candidate_url in (
                    "https://www.zilinskazupa.sk/",
                    "https://zilinskazupa.sk/",
                ):
                    host = candidate_url.split("/")[2]
                    probe_item = {"url": candidate_url}
                    try:
                        probe_item["dns"] = sorted({
                            result[4][0] for result in socket.getaddrinfo(
                                host, 443, type=socket.SOCK_STREAM
                            )
                        })
                    except Exception as exc:
                        probe_item["dns_error"] = f"{type(exc).__name__}: {exc}"

                    try:
                        request = Request(
                            candidate_url,
                            headers={"User-Agent": "Mozilla/5.0 (compatible; PortalDiagnostics/1.0)"},
                        )
                        with urlopen(request, timeout=20) as probe:
                            raw = probe.read(200000)
                            probe_text = raw.decode("utf-8", errors="replace")
                            title_match = re.search(
                                r"<title[^>]*>(.*?)</title>",
                                probe_text,
                                flags=re.IGNORECASE | re.DOTALL,
                            )
                            probe_item["http"] = {
                                "success": 200 <= probe.status < 400,
                                "status": probe.status,
                                "final_url": probe.geturl(),
                                "content_type": probe.headers.get("Content-Type"),
                                "bytes_read": len(raw),
                                "title": re.sub(r"\s+", " ", title_match.group(1)).strip()
                                    if title_match else None,
                            }
                            if probe_item["http"]["success"] and selected_url is None:
                                selected_url = candidate_url
                    except HTTPError as exc:
                        probe_item["http"] = {
                            "success": False,
                            "status": exc.code,
                            "error": str(exc),
                        }
                    except Exception as exc:
                        probe_item["http"] = {
                            "success": False,
                            "error": f"{type(exc).__name__}: {exc}",
                        }
                    host_probes.append(probe_item)

                item["host_probes"] = host_probes
                item["dns_probe"] = {
                    p["url"]: p.get("dns", p.get("dns_error")) for p in host_probes
                }
                item["http_probe"] = {
                    p["url"]: p.get("http") for p in host_probes
                }

                if selected_url is None:
                    item["errors"].append(
                        "HTTP test zlyhal pre www aj základnú doménu ŽSK."
                    )
                    page.close()
                    report["overall_success"] = False
                    report["targets"].append(item)
                    continue

                target["url"] = selected_url
                item["selected_url"] = selected_url

            try:
                # "commit" separates basic server response from a page whose
                # scripts/resources delay DOMContentLoaded.
                response = page.goto(
                    target["url"],
                    wait_until="commit",
                    timeout=45000,
                )
                try:
                    page.wait_for_load_state("domcontentloaded", timeout=20000)
                except Exception as exc:
                    item["errors"].append(
                        f"DOM sa nenačítal v limite 20 s: {type(exc).__name__}: {exc}"
                    )

                try:
                    page.wait_for_load_state("networkidle", timeout=10000)
                except Exception:
                    item["errors"].append(
                        "Stránka nedosiahla networkidle v limite; pokračujem s dostupným obsahom."
                    )

                page.wait_for_timeout(1500)

                item["http_status"] = response.status if response else None
                item["final_url"] = page.url
                item["title"] = page.title()

                try:
                    item["page_text_preview"] = re.sub(
                        r"\s+", " ", page.locator("body").inner_text(timeout=10000)
                    )[:3000]
                except Exception as exc:
                    item["page_text_preview"] = ""
                    item["errors"].append(
                        f"Nepodarilo sa prečítať text stránky: {type(exc).__name__}: {exc}"
                    )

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
                if response:
                    item["http_status"] = response.status
                try:
                    item["final_url"] = page.url
                    item["title"] = page.title()
                    (OUT / f"{target['name']}_partial.html").write_text(
                        page.content(), encoding="utf-8"
                    )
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
                    "host_probes": t.get("host_probes"),
                    "http_probe": t.get("http_probe"),
                    "dns_probe": t.get("dns_probe"),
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
