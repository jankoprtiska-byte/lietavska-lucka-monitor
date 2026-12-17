#!/usr/bin/env python3
"""Discover and test RSS/Atom feeds exposed by the Lietavska Lucka eSMAO portal."""
import json
import re
import time
from datetime import datetime, timezone
from html.parser import HTMLParser
from urllib.parse import urljoin, urlparse
import xml.etree.ElementTree as ET
import requests

BASE = "https://lietavskalucka.esmao.sk"
PAGES = [
    BASE + "/",
    BASE + "/ako-pracovat-s-portalom",
    BASE + "/cms/novinky",
    BASE + "/cms/novinky/zoznam?CompanyOwnerID=1323",
    BASE + "/edem/uradna-tabula/zoznam",
]
CANDIDATE_PATHS = [
    "/rss", "/rss.xml", "/rss/", "/rss/aktuality", "/rss/novinky",
    "/rss/uradna-tabula", "/feed", "/feed.xml", "/atom.xml",
    "/cms/novinky/rss", "/edem/uradna-tabula/rss",
]
HEADERS = {"User-Agent": "Mozilla/5.0 (compatible; LietavskaLuckaMonitor/1.0; +https://github.com/jankoprtiska-byte/lietavska-lucka-monitor)"}

class Links(HTMLParser):
    def __init__(self):
        super().__init__()
        self.links = []
    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag.lower() == "link":
            rel = (a.get("rel") or "").lower()
            typ = (a.get("type") or "").lower()
            href = a.get("href")
            if href and ("alternate" in rel or "rss" in typ or "atom" in typ):
                self.links.append({"kind": "head_link", "rel": rel, "type": typ, "href": href})
        if tag.lower() == "a":
            href = a.get("href")
            title = (a.get("title") or "").strip()
            if href and re.search(r"rss|atom|feed", href + " " + title, re.I):
                self.links.append({"kind": "anchor", "title": title, "href": href})

def inspect_url(session, url):
    item = {"url": url}
    try:
        r = session.get(url, headers=HEADERS, timeout=(15, 35), allow_redirects=True)
        body = r.content[:1_500_000]
        item.update(status_code=r.status_code, final_url=r.url,
                    content_type=r.headers.get("Content-Type", ""),
                    bytes=len(r.content))
        if r.status_code == 200 and (b"<rss" in body.lower() or b"<feed" in body.lower() or "xml" in r.headers.get("Content-Type", "").lower()):
            try:
                root = ET.fromstring(body)
                item["xml_root"] = root.tag
                item["items_count"] = len(root.findall(".//item")) + len(root.findall(".//{http://www.w3.org/2005/Atom}entry"))
                item["sample_titles"] = [
                    (node.findtext("title") or node.findtext("{http://www.w3.org/2005/Atom}title") or "").strip()
                    for node in (root.findall(".//item") + root.findall(".//{http://www.w3.org/2005/Atom}entry"))[:5]
                ]
                item["valid_feed"] = True
            except Exception as e:
                item["xml_error"] = str(e)
        if "text/html" in item.get("content_type", "") and url in PAGES:
            parser = Links()
            parser.feed(r.text)
            item["discovered_links"] = parser.links
    except Exception as e:
        item["error"] = str(e)
    return item

def main():
    s = requests.Session()
    results = []
    seen = set()
    for url in PAGES:
        result = inspect_url(s, url)
        results.append(result)
        for link in result.get("discovered_links", []):
            candidate = urljoin(url, link["href"])
            if urlparse(candidate).netloc == urlparse(BASE).netloc and candidate not in seen:
                seen.add(candidate)
    for path in CANDIDATE_PATHS:
        seen.add(urljoin(BASE, path))
    for url in sorted(seen):
        results.append(inspect_url(s, url))
        time.sleep(0.15)
    valid = [r for r in results if r.get("valid_feed")]
    report = {
        "checked_at_utc": datetime.now(timezone.utc).isoformat(),
        "portal": BASE,
        "pages_checked": len(PAGES),
        "endpoints_checked": len(results) - len(PAGES),
        "valid_feed_count": len(valid),
        "valid_feeds": valid,
        "results": results,
        "complete": all("error" not in r for r in results if r.get("url") in PAGES),
    }
    import os
    os.makedirs("diagnostics", exist_ok=True)
    with open("diagnostics/esmao_rss_probe.json", "w", encoding="utf-8") as f:
        json.dump(report, f, ensure_ascii=False, indent=2)
    print(json.dumps({k: report[k] for k in ("checked_at_utc", "pages_checked", "endpoints_checked", "valid_feed_count", "valid_feeds", "complete")}, ensure_ascii=False, indent=2))
    if not report["complete"]:
        raise SystemExit("One or more eSMAO source pages could not be checked; see diagnostic artifact.")

if __name__ == "__main__":
    main()
