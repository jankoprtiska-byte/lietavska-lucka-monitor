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
from urllib.parse import urljoin, urlparse

import requests
from ocr_fallback import extract_pdf_text_with_fallback
from change_diff import analysis_record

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
DOCUMENTS_PATH = Path("state/zsk_rss_documents.json")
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


class LinkExtractor(HTMLParser):
    def __init__(self):
        super().__init__()
        self.links = []
        self.current_index = None

    def handle_starttag(self, tag, attrs):
        if tag.lower() != "a":
            return
        attrs = dict(attrs)
        href = (attrs.get("href") or "").strip()
        if href:
            self.links.append((href, ""))
            self.current_index = len(self.links) - 1

    def handle_endtag(self, tag):
        if tag.lower() == "a":
            self.current_index = None

    def handle_data(self, data):
        if data and data.strip() and self.current_index is not None:
            href, label = self.links[self.current_index]
            self.links[self.current_index] = (href, (label + " " + data.strip()).strip())


def extract_pdf_links(markup, base_url):
    parser = LinkExtractor()
    try:
        parser.feed(markup or "")
    except Exception:
        return []
    found = []
    for href, label in parser.links:
        absolute = urljoin(base_url or BASE, href)
        parsed = urlparse(absolute)
        if parsed.scheme not in ("http", "https"):
            continue
        if parsed.path.casefold().endswith(".pdf") or "pdf" in label.casefold():
            if absolute not in found:
                found.append(absolute)
    return found


def extract_item_documents(session, item):
    """Discover PDF attachments on a new RSS item and extract searchable text."""
    links = list(item.get("attachment_links", []))
    discovery_error = None
    article_url = item.get("link")
    if article_url and urlparse(article_url).path.casefold().endswith(".pdf") and article_url not in links:
        links.append(article_url)
    if article_url and not urlparse(article_url).path.casefold().endswith(".pdf"):
        try:
            page = session.get(
                article_url,
                headers={**HEADERS, "Accept": "text/html,application/xhtml+xml,*/*;q=0.8"},
                timeout=TIMEOUT,
            )
            page.raise_for_status()
            for url in extract_pdf_links(page.text, page.url):
                if url not in links:
                    links.append(url)
        except Exception as exc:
            discovery_error = f"{type(exc).__name__}: {exc}"

    documents = []
    for url in links[:5]:
        record = {
            "url": url,
            "title": urlparse(url).path.rsplit("/", 1)[-1] or item.get("title"),
            "download_status": "pending",
            "content_status": "not_extracted",
            "extraction_method": None,
            "text": None,
            "pages": [],
        }
        try:
            response = session.get(url, headers=HEADERS, timeout=TIMEOUT)
            response.raise_for_status()
            body = response.content
            content_type = response.headers.get("Content-Type", "").casefold()
            if len(body) > 25 * 1024 * 1024:
                record["download_status"] = "too_large"
                record["error"] = "PDF prekračuje limit 25 MiB."
            elif "pdf" not in content_type and not body.lstrip().startswith(b"%PDF"):
                record["download_status"] = "not_pdf"
                record["error"] = f"Adresa nevrátila PDF (Content-Type: {content_type or 'neuvedený'})."
            else:
                record["download_status"] = "downloaded"
                text, method, complete, pages = extract_pdf_text_with_fallback(
                    body, language="slk+eng", max_pages=40
                )
                record.update({
                    "content_status": "text_extracted" if complete else ("text_partial" if text else "extraction_failed"),
                    "extraction_method": method,
                    "text": text,
                    "pages": pages,
                    "page_count": len(pages),
                    "characters": len(text or ""),
                })
        except Exception as exc:
            record["download_status"] = "failed"
            record["content_status"] = "extraction_failed"
            record["error"] = f"{type(exc).__name__}: {exc}"
        documents.append(record)
    return documents, discovery_error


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
        raw_description = node.findtext("description") or ""
        description = plain_text(raw_description)
        encoded = node.find("content:encoded", NS)
        raw_content = encoded.text if encoded is not None and encoded.text else ""
        content = plain_text(raw_content)
        raw_pdf_links = extract_pdf_links(raw_description, link)
        attachment_links = raw_pdf_links + [
            u for u in extract_pdf_links(raw_content, link) if u not in raw_pdf_links
        ]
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
            "attachment_links": attachment_links,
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
                for attachment in item.get("attachment_links", []):
                    if attachment not in merged[key].setdefault("attachment_links", []):
                        merged[key]["attachment_links"].append(attachment)

    try:
        baseline_dt = datetime.fromisoformat(baseline_at.replace("Z", "+00:00")).astimezone(timezone.utc)
    except Exception:
        baseline_dt = datetime(2026, 12, 18, 20, 29, 51, tzinfo=timezone.utc)
    new_items = []
    changed_items = []
    snapshots = state.get("item_snapshots", {}) if isinstance(state.get("item_snapshots", {}), dict) else {}
    for key, item in merged.items():
        if key in seen:
            previous = snapshots.get(key, {})
            old_text = previous.get("text", "")
            current_text = "\n".join(x for x in (item.get("title", ""), item.get("description", ""), item.get("content", "")) if x)
            if old_text and norm(old_text) != norm(current_text):
                changed_items.append(analysis_record(
                    source="zsk_rss", item_id=key, title=item.get("title") or key,
                    url=item.get("link") or key, category="rss_article",
                    before=old_text, after=current_text,
                    changed_at=datetime.now(timezone.utc).isoformat()
                ))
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

    # Inspect only newly published article pages; extract linked PDFs with
    # native text first and Tesseract fallback for scanned pages.
    document_errors = []
    for item in new_items:
        documents, discovery_error = extract_item_documents(session, item)
        item["documents"] = documents
        if discovery_error:
            item["document_discovery_error"] = discovery_error
            document_errors.append({"item": item.get("title"), "error": discovery_error})
        document_text = " ".join(d.get("text") or "" for d in documents)
        combined = norm(" ".join((item.get("title", ""), item.get("description", ""), document_text)))
        item["is_cement_plant"] = "cementar" in combined
        item["is_location_related"] = "lietavska lucka" in combined
        item["is_air_quality_related"] = any(term in combined for term in AIR_TERMS)
        item["matched_terms"] = [term for term in TOPIC_TERMS if norm(term) in combined]

    # Compact curated catalogue: preserve only metadata, never full RSS bodies.
    # This separates topical baseline records from the broad feed de-duplication set.
    catalog_items = []
    for key, item in merged.items():
        # Classify from the headline, RSS excerpt and any PDF attached to this item.
        # Avoid crawling unrelated site-wide references from the article body.
        document_text = " ".join(d.get("text") or "" for d in item.get("documents", []))
        headline_excerpt = norm(" ".join((item.get("title", ""), item.get("description", ""), document_text)))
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
        archive_generated_at = datetime.now(timezone.utc).isoformat()
        archive = {"schema_version": "1.0", "source": "zsk_rss_pdf_archive",
                   "generated_at": archive_generated_at, "documents": []}
        if DOCUMENTS_PATH.exists():
            try:
                archive = json.loads(DOCUMENTS_PATH.read_text(encoding="utf-8"))
            except Exception:
                pass
        archived = {d.get("url"): d for d in archive.get("documents", []) if d.get("url")}
        for item in new_items:
            for document in item.get("documents", []):
                archived[document["url"]] = {
                    **document, "parent_item_id": item.get("key"),
                    "parent_title": item.get("title"), "parent_url": item.get("link"),
                    "first_seen_at": archived.get(document["url"], {}).get("first_seen_at", archive_generated_at),
                    "last_checked_at": archive_generated_at,
                }
        archive["generated_at"] = archive_generated_at
        archive["documents"] = sorted(archived.values(), key=lambda d: d.get("last_checked_at", ""), reverse=True)[:500]
        DOCUMENTS_PATH.parent.mkdir(parents=True, exist_ok=True)
        DOCUMENTS_PATH.write_text(json.dumps(archive, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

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
        "changed_items_count": len(changed_items),
        "changed_items": changed_items,
        "new_cement_plant_items_count": len(new_cement),
        "new_location_items_count": len(new_location),
        "new_air_quality_items_count": len(new_air),
        "new_relevant_items_count": len(new_relevant),
        "documents_discovered_count": sum(len(x.get("documents", [])) for x in new_items),
        "documents_extracted_count": sum(1 for x in new_items for d in x.get("documents", []) if d.get("content_status") == "text_extracted"),
        "documents_partial_count": sum(1 for x in new_items for d in x.get("documents", []) if d.get("content_status") == "text_partial"),
        "document_errors": document_errors,
        "documents": [d for x in new_items for d in x.get("documents", [])],
        "new_items": new_items,
        "new_cement_plant_items": new_cement,
        "new_location_items": new_location,
        "new_air_quality_items": new_air,
        "new_relevant_items": new_relevant,
        "feeds": [{k: v for k, v in f.items() if k != "items"} for f in feeds],
    }
    REPORT_JSON.parent.mkdir(parents=True, exist_ok=True)
    REPORT_JSON.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")

    analysis_queue = []
    for item in new_items:
        body = "\n".join(x for x in (item.get("title", ""), item.get("description", ""), item.get("content", ""),
                                      " ".join(d.get("text") or "" for d in item.get("documents", []))) if x)
        analysis_queue.append(analysis_record(
            source="zsk_rss", item_id=item.get("key"), title=item.get("title") or item.get("key"),
            url=item.get("link") or item.get("key"), category="new_rss_article",
            before="", after=body, changed_at=report["generated_at"]
        ))
    analysis_queue.extend(changed_items)
    if analysis_queue and not errors and not baseline_mode:
        pending_path = Path("state/change_analysis_pending.json")
        pending_path.parent.mkdir(parents=True, exist_ok=True)
        existing = json.loads(pending_path.read_text(encoding="utf-8")) if pending_path.exists() else {"schema_version":"1.0","records":[]}
        existing["records"] = (existing.get("records", []) + analysis_queue)[-200:]
        existing["generated_at"] = report["generated_at"]
        pending_path.write_text(json.dumps(existing, ensure_ascii=False, indent=2)+"\n", encoding="utf-8")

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
        f"- Nájdené PDF prílohy: {report['documents_discovered_count']}",
        f"- PDF s úplným textom: {report['documents_extracted_count']}",
        f"- PDF s čiastočným textom: {report['documents_partial_count']}",
        "",
    ]
    if report["documents"]:
        lines.extend(["## PDF dokumenty a extrahovaný text", ""])
        for document in report["documents"]:
            lines.extend([
                f"### {document.get('title') or 'PDF dokument'}",
                f"- Odkaz na originál: {document['url']}",
                f"- Stav: {document.get('content_status')} | metóda: {document.get('extraction_method') or '—'}",
                f"- Strany: {document.get('page_count', 0)} | znakov: {document.get('characters', 0)}",
                "",
                (document.get("text") or document.get("error") or "Text sa nepodarilo získať.")[:5000],
                "",
            ])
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
    state["item_snapshots"] = {
        key: {"title": item.get("title"), "text": "\n".join(x for x in (item.get("title", ""), item.get("description", ""), item.get("content", "")) if x),
              "updated_at": report["generated_at"]}
        for key, item in merged.items()
    }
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
