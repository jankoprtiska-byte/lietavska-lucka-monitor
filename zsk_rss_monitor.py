#!/usr/bin/env python3
"""Daily ŽSK RSS monitor. Uses public RSS only; does not bypass CAPTCHA."""
import json
import re
import sys
import unicodedata
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from html.parser import HTMLParser
from pathlib import Path

import requests

BASE = "https://zilinskazupa.sk"
FEEDS = {
    "search_lietavska_lucka": ("/", {"s": "Lietavska Lucka", "feed": "rss2"}),
    "search_lietavska_lucka_page2": ("/", {"s": "Lietavska Lucka", "feed": "rss2", "paged": "2"}),
    "search_lietavska_lucka_page3": ("/", {"s": "Lietavska Lucka", "feed": "rss2", "paged": "3"}),
    "search_lietavska_lucka_page4": ("/", {"s": "Lietavska Lucka", "feed": "rss2", "paged": "4"}),
    "search_cement": ("/", {"s": "cement", "feed": "rss2"}),
    "search_cement_page2": ("/", {"s": "cement", "feed": "rss2", "paged": "2"}),
    "search_cementarne": ("/", {"s": "cementárne", "feed": "rss2"}),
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
STATE_PATH = Path("state/zsk_rss_seen.json")
REPORT_JSON = Path("state/zsk_rss_latest.json")
REPORT_MD = Path("state/zsk_rss_latest.md")
NS = {"content": "http://purl.org/rss/1.0/modules/content/"}
AIR_TERMS = ("ovzdus", "prach", "emisi", "znecisten", "kvalita ovzdusia", "monitorovan")
TOPIC_TERMS = ("lietavska lucka", "cementar", "cement", "ovzdus", "prach", "emisi", "znecisten")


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


def parse_date(value):
    if not value:
        return None
    try:
        dt = parsedate_to_datetime(value)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt.astimezone(timezone.utc).isoformat()
    except Exception:
        return None


def load_state():
    if not STATE_PATH.exists():
        return {"baseline_at": datetime.now(timezone.utc).isoformat(), "updated_at": None, "seen_ids": []}
    return json.loads(STATE_PATH.read_text(encoding="utf-8"))


def fetch_feed(session, name, path, params):
    url = BASE + path
    prepared_url = requests.Request("GET", url, params=params).prepare().url
    response = session.get(url, params=params, headers=HEADERS, timeout=TIMEOUT)
    response.raise_for_status()
    root = ET.fromstring(response.content)
    channel = root.find("channel")
    if channel is None:
        raise ValueError(f"{name}: XML nemá RSS <channel>")
    items = []
    for node in channel.findall("item"):
        title = (node.findtext("title") or "").strip()
        link = (node.findtext("link") or "").strip()
        guid = (node.findtext("guid") or "").strip()
        pub_date = (node.findtext("pubDate") or "").strip()
        description = plain_text(node.findtext("description") or "")
        encoded = node.find("content:encoded", NS)
        content = plain_text(encoded.text if encoded is not None and encoded.text else "")
        categories = [(c.text or "").strip() for c in node.findall("category") if (c.text or "").strip()]
        full_text = " ".join(x for x in (title, description, content) if x)
        # Alert classification is based on headline + RSS excerpt, not the full
        # body where unrelated footer/archive references can cause false matches.
        summary_text = " ".join(x for x in (title, description) if x)
        normalized = norm(summary_text)
        key = link or guid
        if not key:
            key = f"{title}|{pub_date}"
        items.append({
            "key": key,
            "title": title,
            "link": link,
            "guid": guid,
            "pub_date": pub_date,
            "published_at": parse_date(pub_date),
            "categories": categories,
            "description": description,
            "content": content,
            "is_cement_plant": "cementar" in normalized,
            "is_location_related": "lietavska lucka" in normalized,
            "is_air_quality_related": any(term in normalized for term in AIR_TERMS),
            "matched_terms": [term for term in TOPIC_TERMS if norm(term) in normalized],
        })
    return {
        "name": name,
        "url": prepared_url,
        "final_url": response.url,
        "status_code": response.status_code,
        "bytes": len(response.content),
        "item_count": len(items),
        "items": items,
    }


def main():
    state = load_state()
    baseline_at = state.get("baseline_at") or "2026-12-18T20:29:51+00:00"
    seen = set(state.get("seen_ids", []))
    baseline_mode = len(seen) == 0
    session = requests.Session()
    feeds = []
    errors = []

    for name, (path, params) in FEEDS.items():
        url = requests.Request("GET", BASE + path, params=params).prepare().url
        print(f"Načítavam {name}: {url}", flush=True)
        try:
            feed = fetch_feed(session, name, path, params)
            feeds.append(feed)
            print(f"  HTTP {feed['status_code']} | {feed['bytes']} B | {feed['item_count']} položiek", flush=True)
        except Exception as exc:
            errors.append({"feed": name, "url": url, "error": f"{type(exc).__name__}: {exc}"})
            print(f"  CHYBA: {type(exc).__name__}: {exc}", flush=True)

    merged = {}
    for feed in feeds:
        for item in feed["items"]:
            key = item["key"]
            if key not in merged:
                merged[key] = {**item, "source_feeds": [feed["name"]]}
            else:
                if feed["name"] not in merged[key]["source_feeds"]:
                    merged[key]["source_feeds"].append(feed["name"])
                for field in ("description", "content"):
                    if len(item.get(field, "")) > len(merged[key].get(field, "")):
                        merged[key][field] = item[field]

    try:
        baseline_dt = datetime.fromisoformat(baseline_at.replace("Z", "+00:00")).astimezone(timezone.utc)
    except Exception:
        baseline_dt = datetime(2026, 12, 18, 20, 29, 51, tzinfo=timezone.utc)
    new_items = []
    for key, item in merged.items():
        if key in seen:
            continue
        published = item.get("published_at")
        if baseline_mode and published:
            try:
                published_dt = datetime.fromisoformat(published.replace("Z", "+00:00")).astimezone(timezone.utc)
                if published_dt < baseline_dt:
                    continue
            except Exception:
                pass
        new_items.append(item)

    # Compact curated catalogue: preserve only metadata, never full RSS bodies.
    # This separates topical baseline records from the broad feed de-duplication set.
    catalog_items = []
    for key, item in merged.items():
        # Classify from the headline and RSS excerpt only. Full article bodies can
        # contain unrelated site-wide references and create misleading matches.
        headline_excerpt = norm(" ".join((item.get("title", ""), item.get("description", ""))))
        topical = norm(headline_excerpt)
        has_local = "lietavska lucka" in topical
        has_cement = any(term in topical for term in ("cementar", "cement"))
        has_air = any(term in topical for term in ("ovzdus", "prach", "emisi", "znecisten"))
        if has_local and (has_cement or has_air):
            relevance = "relevant"
            reason = "local_reference_with_cement_or_air_quality_topic"
        elif has_cement and has_air:
            relevance = "review"
            reason = "cement_and_air_quality_without_local_reference"
        else:
            relevance = "out_of_scope"
            reason = "no_direct_topic_match_in_title_or_excerpt"
        if relevance != "out_of_scope":
            catalog_items.append({
                "item_id": key,
                "title": item.get("title"),
                "url": item.get("link") or key,
                "published_at": item.get("published_at"),
                "source_feeds": item.get("source_feeds", []),
                "relevance": relevance,
                "classification_reason": reason,
                "baseline_status": "known" if key in seen else "new_since_baseline"
            })
    catalog = {
        "schema_version": "1.0",
        "source": "zsk_rss",
        "baseline_at": baseline_at,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "feeds_succeeded": len(feeds),
        "feeds_expected": len(FEEDS),
        "unique_items_scanned": len(merged),
        "catalogued_items": len(catalog_items),
        "items": sorted(catalog_items, key=lambda x: x.get("published_at") or "", reverse=True)
    }
    if not errors:
        Path("state/zsk_rss_catalog.json").write_text(
            json.dumps(catalog, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )

    new_items.sort(key=lambda x: x.get("published_at") or "", reverse=True)
    new_cement = [x for x in new_items if x["is_cement_plant"]]
    new_location = [x for x in new_items if x["is_location_related"]]
    new_air = [x for x in new_items if x["is_air_quality_related"]]
    new_relevant = [x for x in new_items if x["is_cement_plant"] or (x["is_location_related"] and x["is_air_quality_related"])]

    report = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "baseline_at": baseline_at,
        "baseline_initialization": baseline_mode,
        "status": "ok" if not errors else "partial",
        "feeds_succeeded": len(feeds),
        "feeds_failed": len(errors),
        "feed_errors": errors,
        "unique_items_scanned": len(merged),
        "new_items_count": len(new_items),
        "new_cement_plant_items_count": len(new_cement),
        "new_location_items_count": len(new_location),
        "new_air_quality_items_count": len(new_air),
        "new_relevant_items_count": len(new_relevant),
        "new_items": new_items,
        "new_cement_plant_items": new_cement,
        "new_location_items": new_location,
        "new_air_quality_items": new_air,
        "new_relevant_items": new_relevant,
        "feeds": [{k: v for k, v in f.items() if k != "items"} for f in feeds],
    }
    REPORT_JSON.parent.mkdir(parents=True, exist_ok=True)
    REPORT_JSON.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")

    lines = [
        "# Denný monitoring ŽSK – Lietavská Lúčka / cementáreň",
        "",
        f"- Kontrola: {report['generated_at']}",
        f"- Stav: {report['status']}",
        f"- Načítané feedy: {len(feeds)}/{len(FEEDS)}",
        f"- Unikátne články v kontrolovaných feedoch: {len(merged)}",
        f"- Nové články od poslednej kontroly: {len(new_items)}",
        f"- Nové články o cementárni: {len(new_cement)}",
        f"- Nové články spomínajúce Lietavskú Lúčku: {len(new_location)}",
        f"- Nové články o kvalite ovzdušia: {len(new_air)}",
        "",
    ]
    if baseline_mode:
        lines.extend(["Prvá kontrola: vytvára sa východiskový zoznam už známych článkov; staršie články sa neoznačujú ako nové.", ""])
    if new_relevant:
        lines.extend(["## Nové relevantné články", ""])
        for item in new_relevant:
            lines.extend([
                f"### {item['title'] or '(bez názvu)'}",
                f"- Dátum: {item['pub_date'] or 'neuvedený'}",
                f"- Odkaz: {item['link']}",
                f"- Zdrojové feedy: {', '.join(item['source_feeds'])}",
                f"- Témy: cementáreň={item['is_cement_plant']}; Lietavská Lúčka={item['is_location_related']}; ovzdušie={item['is_air_quality_related']}",
                "",
                item.get("description", ""),
                "",
            ])
    else:
        lines.extend(["## Nové relevantné články", "", "Nenašli sa žiadne nové články o cementárni ani nové články spájajúce Lietavskú Lúčku s kvalitou ovzdušia.", ""])
    if new_items and not new_relevant:
        lines.extend(["## Ostatné nové články", ""])
        for item in new_items:
            lines.append(f"- {item['pub_date'] or 'bez dátumu'} – [{item['title'] or item['link']}]({item['link']})")
    if errors:
        lines.extend(["## Chyby pri načítaní", ""])
        for error in errors:
            lines.append(f"- {error['feed']}: {error['error']}")
    REPORT_MD.write_text("\n".join(lines) + "\n", encoding="utf-8")

    if errors:
        print("Monitoring skončil s chybami; stav seen sa nebude aktualizovať.", flush=True)
        return 1

    all_seen = set(seen)
    all_seen.update(merged.keys())
    state["baseline_at"] = baseline_at
    state["updated_at"] = report["generated_at"]
    state["seen_ids"] = sorted(all_seen)[-2000:]
    STATE_PATH.parent.mkdir(parents=True, exist_ok=True)
    STATE_PATH.write_text(json.dumps(state, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    print(json.dumps({k: report[k] for k in (
        "status", "feeds_succeeded", "unique_items_scanned", "new_items_count",
        "new_cement_plant_items_count", "new_location_items_count",
        "new_air_quality_items_count", "new_relevant_items_count"
    )}, ensure_ascii=False), flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
