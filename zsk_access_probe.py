import json
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from urllib.parse import urljoin

import requests

BASE_URL = "https://zilinskazupa.sk"
HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/124.0.0.0 Safari/537.36"
    ),
    "Accept": "text/html,application/xhtml+xml,application/xml,application/json;q=0.9,*/*;q=0.8",
    "Accept-Language": "sk-SK,sk;q=0.9,en;q=0.8",
}

TIMEOUT = 20
DELAY_SECONDS = 1.0

# Zoznam cieľov na otestovanie (rozdelené podľa typu prístupu)
TARGETS = [
    # 1. WordPress REST API
    ("wp_api_posts", "json", "/wp-json/wp/v2/posts?per_page=5"),
    ("wp_api_pages", "json", "/wp-json/wp/v2/pages?per_page=5"),
    ("wp_api_media", "json", "/wp-json/wp/v2/media?per_page=5"),
    ("wp_api_search_ll", "json", "/wp-json/wp/v2/search?search=Lietavska+Lucka&per_page=5"),
    ("wp_api_types", "json", "/wp-json/wp/v2/types"),
    # 2. RSS / Atom feedy
    ("rss_main", "xml", "/feed/"),
    ("rss_aktuality", "xml", "/category/aktuality/feed/"),
    ("rss_search_ll", "xml", "/?s=Lietavska+Lucka&feed=rss2"),
    # 3. XML Sitemapy a robots.txt
    ("robots_txt", "text", "/robots.txt"),
    ("wp_sitemap", "xml", "/wp-sitemap.xml"),
    ("sitemap_index", "xml", "/sitemap_index.xml"),
    ("sitemap_xml", "xml", "/sitemap.xml"),
    # 4. Kľúčové HTML sekcie
    ("html_home", "html", "/"),
    ("html_search_ll", "html", "/?s=Lietavska+Lucka"),
    ("html_search_cementaren", "html", "/?s=cementaren"),
]


def detect_protection(body_lower: str) -> list[str]:
    flags = []
    markers = {
        "hcaptcha": ["hcaptcha", "h-captcha"],
        "recaptcha": ["recaptcha", "g-recaptcha"],
        "cloudflare": ["cf-chl-", "just a moment...", "cloudflare"],
        "wp_login_redirect": ["wp-login.php"],
    }
    for name, terms in markers.items():
        if any(t in body_lower for t in terms):
            flags.append(name)
    return flags


def probe_target(session: requests.Session, name: str, kind: str, path: str) -> dict[str, Any]:
    url = urljoin(BASE_URL, path)
    result: dict[str, Any] = {
        "name": name,
        "kind": kind,
        "url": url,
        "ok": False,
        "status_code": None,
        "content_type": None,
        "bytes": 0,
        "protection_flags": [],
        "sample": "",
        "error": None,
    }
    try:
        resp = session.get(url, headers=HEADERS, timeout=TIMEOUT, allow_redirects=True)
        result["status_code"] = resp.status_code
        result["final_url"] = resp.url
        result["content_type"] = resp.headers.get("Content-Type", "")
        result["bytes"] = len(resp.content)

        text = resp.text or ""
        result["protection_flags"] = detect_protection(text[:15000].lower())
        result["sample"] = text[:300].replace("\n", " ").replace("\r", " ").strip()

        if resp.status_code == 200 and not result["protection_flags"]:
            if kind == "json":
                parsed = resp.json()
                result["ok"] = True
                result["json_type"] = type(parsed).__name__
                result["item_count"] = len(parsed) if isinstance(parsed, (list, dict)) else None
            elif kind == "xml":
                result["ok"] = any(tag in text[:2000].lower() for tag in ["<?xml", "<rss", "<urlset", "<sitemapindex", "<feed"])
            elif kind == "text":
                result["ok"] = len(text.strip()) > 0
            elif kind == "html":
                result["ok"] = "<html" in text[:2000].lower()
    except Exception as exc:
        result["error"] = f"{type(exc).__name__}: {exc}"
    return result


def main() -> int:
    session = requests.Session()
    report = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "base_url": BASE_URL,
        "results": [],
    }

    print(f"Spúšťam diagnostiku pre {BASE_URL} ...\n")
    for idx, (name, kind, path) in enumerate(TARGETS):
        res = probe_target(session, name, kind, path)
        report["results"].append(res)
        status = res["status_code"] if res["status_code"] is not None else "ERR"
        mark = "OK" if res["ok"] else "NO"
        flags = f" flags={res['protection_flags']}" if res["protection_flags"] else ""
        err = f" error={res['error']}" if res["error"] else ""
        print(f"[{mark}] {name:24s} | HTTP {str(status):>3s} | {res['bytes']:>7d} B{flags}{err}")
        if idx < len(TARGETS) - 1:
            time.sleep(DELAY_SECONDS)

    out_path = Path("diagnostics/zsk_access_probe.json")
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\nVýsledok uložený do: {out_path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
