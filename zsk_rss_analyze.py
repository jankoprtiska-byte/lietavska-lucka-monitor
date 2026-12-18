#!/usr/bin/env python3
"""Download and analyze publicly available ŽSK RSS feeds; do not bypass CAPTCHA."""
import csv
import json
import re
import sys
import unicodedata
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from html.parser import HTMLParser
from pathlib import Path

import requests

BASE = "https://zilinskazupa.sk"
FEEDS = {
    "search_lietavska_lucka": ("/", {"s": "Lietavska Lucka", "feed": "rss2"}),
    "search_lietavska_lucka_page2": ("/", {"s": "Lietavska Lucka", "feed": "rss2", "paged": "2"}),
    "search_lietavska_lucka_page3": ("/", {"s": "Lietavska Lucka", "feed": "rss2", "paged": "3"}),
    "search_lietavska_lucka_page4": ("/", {"s": "Lietavska Lucka", "feed": "rss2", "paged": "4"}),
    "search_lietavska_lucka_page5": ("/", {"s": "Lietavska Lucka", "feed": "rss2", "paged": "5"}),
    "search_lietavska_lucka_100": ("/", {"s": "Lietavska Lucka", "feed": "rss2", "posts_per_rss": "100"}),
    "search_cementaren": ("/", {"s": "cementaren", "feed": "rss2"}),
    "search_cement": ("/", {"s": "cement", "feed": "rss2"}),
    "search_cement_page2": ("/", {"s": "cement", "feed": "rss2", "paged": "2"}),
    "search_cement_page3": ("/", {"s": "cement", "feed": "rss2", "paged": "3"}),
    "search_cement_100": ("/", {"s": "cement", "feed": "rss2", "posts_per_rss": "100"}),
    "search_cementaren_accent": ("/", {"s": "cementáreň", "feed": "rss2"}),
    "search_cementarne_accent": ("/", {"s": "cementárne", "feed": "rss2"}),
    "search_prevadzka_cementarne": ("/", {"s": "prevádzkou cementárne", "feed": "rss2"}),
    "main": ("/feed/", {}),
    "aktuality": ("/category/aktuality/feed/", {}),
}
HEADERS = {
    "User-Agent": "Mozilla/5.0 (compatible; LietavskaLuckaMonitor/1.0; +https://github.com/jankoprtiska-byte/lietavska-lucka-monitor)",
    "Accept": "application/rss+xml, application/xml, text/xml;q=0.9, */*;q=0.8",
    "Accept-Language": "sk-SK,sk;q=0.9,en;q=0.8",
}
TIMEOUT = 35
NS = {"content": "http://purl.org/rss/1.0/modules/content/"}
TOPIC_KEYWORDS = [
    "lietavska lucka", "cementaren", "cement", "prach", "emisie",
    "ovzdusie", "znecistenie", "kvalita ovzdusia",
]


class TextExtractor(HTMLParser):
    def __init__(self):
        super().__init__()
        self.parts = []

    def handle_data(self, data):
        if data and data.strip():
            self.parts.append(data.strip())


def plain_text(value):
    parser = TextExtractor()
    try:
        parser.feed(value or "")
        return re.sub(r"\s+", " ", " ".join(parser.parts)).strip()
    except Exception:
        return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", value or "")).strip()


def norm(value):
    value = unicodedata.normalize("NFKD", value or "")
    value = "".join(c for c in value if not unicodedata.combining(c))
    return re.sub(r"\s+", " ", value.casefold()).strip()


def child_text(node, path):
    found = node.find(path)
    return (found.text or "").strip() if found is not None and found.text else ""


def parse_feed(name, requested_url, response):
    root = ET.fromstring(response.content)
    channel = root.find("channel")
    if channel is None:
        raise ValueError(f"{name}: XML nemá očakávaný RSS <channel>")
    items = []
    for item in channel.findall("item"):
        title = child_text(item, "title")
        link = child_text(item, "link")
        guid = child_text(item, "guid")
        pub_date = child_text(item, "pubDate")
        description = child_text(item, "description")
        encoded = item.find("content:encoded", NS)
        content_html = encoded.text if encoded is not None and encoded.text else ""
        categories = [((c.text or "").strip()) for c in item.findall("category") if (c.text or "").strip()]
        description_text = plain_text(description)
        content_text = plain_text(content_html)
        full_text = " ".join(x for x in (title, description_text, content_text) if x)
        normalized = norm(full_text)
        matches = [kw for kw in TOPIC_KEYWORDS if norm(kw) in normalized]
        items.append({
            "title": title,
            "link": link,
            "guid": guid,
            "pub_date": pub_date,
            "categories": categories,
            "description": description_text,
            "content": content_text,
            "matched_keywords": matches,
            "contains_lietavska_lucka": "lietavska lucka" in normalized,
            "contains_cement_topic": "cement" in normalized,
            "contains_cement_plant_topic": "cementarn" in normalized,
            "contains_air_quality_topic": any(x in normalized for x in ("ovzdus", "prach", "emisi", "znecisten", "kvalita ovzdusia")),
        })
    return {
        "name": name,
        "requested_url": requested_url,
        "final_url": response.url,
        "http_status": response.status_code,
        "content_type": response.headers.get("Content-Type", ""),
        "bytes": len(response.content),
        "channel_title": child_text(channel, "title"),
        "channel_description": child_text(channel, "description"),
        "channel_link": child_text(channel, "link"),
        "item_count": len(items),
        "items": items,
    }


def main():
    out = Path("diagnostics/zsk_rss")
    out.mkdir(parents=True, exist_ok=True)
    session = requests.Session()
    feeds = []
    errors = []
    no_more_results = []
    for name, (path, params) in FEEDS.items():
        url = BASE + path
        prepared_url = requests.Request("GET", url, params=params).prepare().url
        print(f"Načítavam {name}: {prepared_url}", flush=True)
        try:
            response = session.get(url, params=params, headers=HEADERS, timeout=TIMEOUT)
            response.raise_for_status()
            feed = parse_feed(name, prepared_url, response)
            feeds.append(feed)
            print(f"  HTTP {feed['http_status']} | {feed['bytes']} B | položiek: {feed['item_count']}", flush=True)
        except Exception as exc:
            status = getattr(getattr(exc, "response", None), "status_code", None)
            if status == 404 and "_page" in name:
                no_more_results.append({"feed": name, "url": prepared_url, "status_code": status})
                print(f"  KONIEC STRÁNKOVANIA: HTTP 404", flush=True)
            else:
                errors.append({"feed": name, "url": prepared_url, "error": f"{type(exc).__name__}: {exc}"})
                print(f"  CHYBA: {type(exc).__name__}: {exc}", flush=True)

    primary = next((f for f in feeds if f["name"] == "search_lietavska_lucka"), None)
    all_items = []
    for feed in feeds:
        for item in feed["items"]:
            all_items.append({"feed": feed["name"], **item})
    unique = {}
    for item in all_items:
        key = item.get("link") or item.get("guid") or (item.get("title"), item.get("pub_date"))
        unique.setdefault(key, item)
    unique_items = list(unique.values())
    relevant = [x for x in unique_items if x["matched_keywords"]]
    report = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "base_url": BASE,
        "feeds": feeds,
        "errors": errors,
        "no_more_results": no_more_results,
        "summary": {
            "feeds_succeeded": len(feeds),
            "feeds_failed": len(errors),
            "search_feed_items": primary["item_count"] if primary else None,
            "all_feed_items_before_deduplication": len(all_items),
            "unique_items_across_feeds": len(unique_items),
            "items_matching_topic_keywords": len(relevant),
            "items_mentioning_lietavska_lucka": sum(1 for x in unique_items if x["contains_lietavska_lucka"]),
            "items_with_cement_keyword": sum(1 for x in unique_items if x["contains_cement_topic"]),
            "items_mentioning_cement_plant": sum(1 for x in unique_items if x["contains_cement_plant_topic"]),
            "pagination_endpoints_empty": len(no_more_results),
            "items_with_air_quality_keyword": sum(1 for x in unique_items if x["contains_air_quality_topic"]),
        },
        "relevant_items": relevant,
    }
    (out / "rss_analysis.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")

    with (out / "rss_items.csv").open("w", newline="", encoding="utf-8-sig") as f:
        writer = csv.DictWriter(f, fieldnames=["feed", "pub_date", "title", "link", "matched_keywords", "description", "content"])
        writer.writeheader()
        for item in unique_items:
            writer.writerow({
                "feed": item["feed"], "pub_date": item["pub_date"], "title": item["title"],
                "link": item["link"], "matched_keywords": "; ".join(item["matched_keywords"]),
                "description": item["description"], "content": item["content"],
            })

    lines = [
        "# Analýza RSS ŽSK",
        "",
        f"- Vygenerované: {report['generated_at']}",
        f"- Úspešne načítané feedy: {len(feeds)}/{len(FEEDS)}",
        f"- Položiek v základnom vyhľadávacom RSS: {report['summary']['search_feed_items']}",
        f"- Unikátnych položiek naprieč feedmi: {len(unique_items)}",
        f"- Položiek so sledovanými kľúčovými slovami: {len(relevant)}",
        f"- Položiek spomínajúcich Lietavskú Lúčku: {report['summary']['items_mentioning_lietavska_lucka']}",
        f"- Položiek obsahujúcich slovo cement (aj stavebné materiály): {report['summary']['items_with_cement_keyword']}",
        f"- Položiek výslovne spomínajúcich cementáreň: {report['summary']['items_mentioning_cement_plant']}",
        f"- Prázdne koncové stránky vyhľadávania (HTTP 404): {report['summary']['pagination_endpoints_empty']}",
        f"- Položiek s témou kvalita ovzdušia/prach/emisie: {report['summary']['items_with_air_quality_keyword']}",
        "",
        "## Počty položiek podľa feedu",
        "",
    ]
    for feed in feeds:
        lines.append(f"- {feed['name']}: {feed['item_count']} položiek, {feed['bytes']} B, HTTP {feed['http_status']}")
    lines.extend(["", "## Položky zachytené kľúčovými slovami", ""])
    for item in sorted(relevant, key=lambda x: x.get("pub_date", ""), reverse=True):
        lines.extend([
            f"### {item['title'] or '(bez názvu)'}",
            f"- Dátum: {item['pub_date'] or 'neuvedený'}",
            f"- Zdroj: {item['feed']}",
            f"- Kľúčové slová: {', '.join(item['matched_keywords'])}",
            f"- Odkaz: {item['link']}",
            "",
        ])
    if errors:
        lines.extend(["## Chyby", ""])
        for error in errors:
            lines.append(f"- {error['feed']}: {error['error']}")
    (out / "README.md").write_text("\n".join(lines) + "\n", encoding="utf-8")

    print("\nSÚHRN:", json.dumps(report["summary"], ensure_ascii=False), flush=True)
    print(f"Výstupy: {out}/rss_analysis.json, rss_items.csv, README.md", flush=True)
    return 1 if not primary else 0


if __name__ == "__main__":
    sys.exit(main())
