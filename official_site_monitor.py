#!/usr/bin/env python3
"""JSON-first, allow-listed monitor for selected official municipal pages.

Pilot mode is read-only with respect to the persistent baseline. It never
solves, bypasses, clicks, or automates hCaptcha. Original attachments are not
stored. Relevant PDFs may be downloaded into memory temporarily for text
extraction, then discarded.
"""
import argparse
import hashlib
import json
import re
import unicodedata
import time
import io
import zipfile
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from html.parser import HTMLParser
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urljoin, urlparse
from urllib.request import Request, urlopen
from ocr_fallback import extract_pdf_text_with_fallback, extract_image_text, is_usable_text
from change_diff import analysis_record

CONFIG = Path("config/official_site_monitor.json")
STATE = Path("state/official_site_seen.json")
ITEM_DIR = Path("data/official_site/items")
LATEST = Path("state/official_site_latest.json")
HISTORY = Path("state/official_site_history.jsonl")
REPORT = Path("diagnostics/official_site_pilot.json")
UA = "Lietavska-Lucka-Information-Monitor/1.0 (+public read-only monitoring; no CAPTCHA automation)"
DOC_EXTS = (".pdf", ".docx", ".doc", ".odt", ".rtf", ".txt")
IMAGE_EXTS = (".png", ".jpg", ".jpeg", ".tif", ".tiff", ".bmp", ".webp")
ATTACHMENT_EXTS = DOC_EXTS + IMAGE_EXTS
HIGH_VALUE = (
    "vzn", "všeobecne záväz", "uznesen", "zápisnic", "zapisnic", "zasadnut",
    "rozpočet", "rozpocet", "záverečný účet", "zaverecny ucet", "audit",
    "stavebn", "územn", "uzem", "invest", "ovzdu", "hluk", "prach", "prasnost", "emisi", "odpad",
    "cement", "vyhlášk", "vyhlask", "rozhodnut", "verejné prerok",
    "verejne prerok", "posudz", "eia", "povolen", "doprava", "cesta",
    "kontrol", "obstarávan", "obstaravan", "zmluv", "rozpoct", "dovodova sprava"
)
SKIP_LABELS = {
    "viac", "čítať viac", "citat viac", "detail", "stiahnuť", "stiahnut",
    "download", "pdf", "doc", "docx", "xls", "x", "ďalej", "dalej",
    "späť", "spat", "predchádzajúca", "nasledujúca"
}

def utcnow():
    return datetime.now(timezone.utc).isoformat()

def sha(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()

def norm(text):
    return re.sub(r"\s+", " ", text or "").strip()

def fold(text):
    value = unicodedata.normalize("NFKD", text or "")
    value = "".join(c for c in value if not unicodedata.combining(c))
    value = re.sub(r"[-_]+", " ", value.casefold())
    return re.sub(r"\s+", " ", value).strip()

class PageParser(HTMLParser):
    DROP = {"script", "style", "noscript", "svg", "nav", "footer", "header"}
    BLOCK = {"p", "li", "tr", "article", "section", "h1", "h2", "h3", "h4", "br"}
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.drop_depth = 0
        self.text_parts = []
        self.links = []
        self.anchor = None
        self.block_parts = []
        self.title = None
        self.in_title = False
    def handle_starttag(self, tag, attrs):
        tag = tag.lower()
        attrs = dict(attrs)
        if tag in self.DROP:
            self.drop_depth += 1
        if self.drop_depth:
            return
        if tag == "title":
            self.in_title = True
        if tag in self.BLOCK and self.block_parts:
            self.block_parts.append(" ")
        if tag == "a" and attrs.get("href"):
            self.anchor = {
                "href": attrs["href"],
                "title_attr": attrs.get("title") or attrs.get("aria-label") or "",
                "text": [],
                "context_before": norm(" ".join(self.block_parts[-30:])),
            }
    def handle_endtag(self, tag):
        tag = tag.lower()
        if tag in self.DROP and self.drop_depth:
            self.drop_depth -= 1
            return
        if self.drop_depth:
            return
        if tag == "title":
            self.in_title = False
        if tag == "a" and self.anchor:
            self.anchor["text"] = norm(" ".join(self.anchor["text"]))
            self.links.append(self.anchor)
            self.anchor = None
        if tag in self.BLOCK:
            self.block_parts.append(" ")
    def handle_data(self, data):
        if self.drop_depth:
            return
        value = norm(data)
        if not value:
            return
        self.text_parts.append(value)
        self.block_parts.append(value)
        if self.anchor is not None:
            self.anchor["text"].append(value)
        if self.in_title:
            self.title = value

def fetch(url, timeout, max_bytes=20_000_000, referer=None):
    headers = {
        "User-Agent": UA,
        "Accept": "text/html,application/pdf,application/octet-stream,*/*",
        "Cache-Control": "no-cache",
    }
    if referer:
        headers["Referer"] = referer
    req = Request(url, headers=headers)
    try:
        with urlopen(req, timeout=timeout) as response:
            body = response.read(max_bytes + 1)
            if len(body) > max_bytes:
                return {"ok": False, "status": response.status, "url": response.geturl(),
                        "content_type": response.headers.get("Content-Type", ""),
                        "error": "response_exceeds_size_limit", "body": b""}
            return {"ok": response.status == 200, "status": response.status,
                    "url": response.geturl(), "content_type": response.headers.get("Content-Type", ""),
                    "body": body, "error": None}
    except HTTPError as exc:
        body = exc.read(200_000)
        return {"ok": False, "status": exc.code, "url": exc.geturl(),
                "content_type": exc.headers.get("Content-Type", ""),
                "retry_after": exc.headers.get("Retry-After"),
                "body": body, "error": "http_error"}
    except (URLError, TimeoutError, OSError) as exc:
        return {"ok": False, "status": None, "url": url, "content_type": "",
                "body": b"", "error": str(exc)}

def is_captcha(result):
    low = result.get("body", b"")[:300_000].lower()
    return "/verify" in (result.get("url") or "").lower() or b"hcaptcha" in low or b"security verification" in low

def item_id(source, url):
    return hashlib.sha256((source + "|" + url).encode("utf-8")).hexdigest()[:20]

def date_hint(text):
    for match in re.finditer(r"(?<!\d)(\d{1,2})\.\s*(\d{1,2})\.\s*(\d{4})(?!\d)", text or ""):
        try:
            from datetime import date
            return date(int(match.group(3)), int(match.group(2)), int(match.group(1))).isoformat() + "T00:00:00Z"
        except ValueError:
            pass
    return None

def classify_attachment(label, source):
    text = fold(norm(label))
    if not text or text in {fold(x) for x in SKIP_LABELS}:
        return "skip"

    # Generic public-safety leaflets are stable reference material, not daily news.
    generic_guidance = (
        "ako postupovat", "odporucania pre obcanov", "pri vzniku poziaru",
        "pri horucavach", "pri extremne nizkych teplotach", "pri snehovej kalamite",
        "pri dopravnej nehode", "pri uniku", "pri zosuvoch",
        "svedkom teroristickeho utoku", "ulozeni bomby", "strelnych zbrani"
    )
    if any(term in text for term in generic_guidance):
        return "skip"

    years = [int(y) for y in re.findall(r"20\d{2}", text)]
    # For multi-year plans use the document's first year, not the latest forecast year.
    if source.get("id") == "rozpocet" and years and min(years) < 2025:
        return "skip"
    if source.get("id") == "hlavna_kontrolorka" and years and max(years) < 2025:
        return "skip"

    # This scanned, locally relevant cement-plant response is a priority OCR document.
    if "list otaz" in text and "lietavska lucka" in text:
        return "extract"

    # Budget-page attachment labels are often only filenames (e.g. 2027_priloha_navrh.pdf).
    # Classify the whole nearby link context and explicitly include the 2027 budget package.
    if source.get("id") == "rozpocet" and any(y >= 2027 for y in years) and any(
        term in text for term in ("navrh", "dovodova", "rozpoct", "schvalen")
    ):
        return "extract"
    if any(k in text for k in (fold(x) for x in HIGH_VALUE)):
        return "extract"
    if source.get("id") in ("oznamy", "uradna_tabula", "zasadnutia", "vzn",
                            "stavebny_urad", "ochrana_ovzdusia"):
        return "link"
    if source.get("priority") == "high" and len(text) >= 12:
        return "link"
    return "skip"

def has_extracted_text(item):
    return (item.get("content_status") == "text_extracted" and isinstance(item.get("text"), str) and bool(item.get("text", "").strip()))

def extraction_failure_reason(item):
    for note in reversed(item.get("notes") or []):
        if isinstance(note, str) and note.startswith(("Extrakcia:", "Extrakcia zlyhala:", "Extrakcia zatiaľ nevykonaná:", "Text sa nezískal:")):
            return note
    return item.get("extraction_method") or "Text dokumentu sa nepodarilo získať."

def clear_extraction_failure_notes(notes):
    if isinstance(notes, str):
        notes = [notes]
    if not isinstance(notes, list):
        return []
    prefixes = ("Extrakcia:", "Extrakcia zlyhala:", "Extrakcia zatiaľ nevykonaná:", "Text sa nezískal:")
    return [note for note in notes if not (isinstance(note, str) and note.startswith(prefixes))]

def extract_pdf_text(body):
    try:
        text, method, complete, _pages = extract_pdf_text_with_fallback(body, language="slk+eng", dpi=300)
        if text:
            return text, method
        return None, method
    except ImportError:
        return None, "pdf_text_extractor_unavailable"
    except Exception as exc:
        return None, "pdf_extraction_error:" + str(exc)[:180]

def extract_office_text(body, extension):
    try:
        with zipfile.ZipFile(io.BytesIO(body)) as archive:
            member = 'word/document.xml' if extension == '.docx' else 'content.xml'
            root = ET.fromstring(archive.read(member))
        chunks = []
        if extension == '.docx':
            for paragraph in root.iter():
                if paragraph.tag.endswith('}p'):
                    value = ''.join(node.text or '' for node in paragraph.iter() if node.tag.endswith('}t'))
                    if value.strip(): chunks.append(value)
        else:
            for paragraph in root.iter():
                if paragraph.tag.endswith('}p') or paragraph.tag.endswith('}h'):
                    value = ''.join(paragraph.itertext()).strip()
                    if value: chunks.append(value)
        value = '\n'.join(chunks).strip()
        return (value, 'docx_xml' if extension == '.docx' else 'odt_xml') if value else (None, 'office_document_contains_no_text')
    except KeyError:
        return None, 'office_document_missing_main_text_part'
    except (zipfile.BadZipFile, ET.ParseError, OSError) as exc:
        return None, 'office_document_parse_error:' + str(exc)[:160]

def extract_attachment_text(body, title, content_type):
    low = (title or '').lower()
    kind = (content_type or '').lower()
    if body.startswith(b'%PDF-') or '.pdf' in low or 'application/pdf' in kind:
        return extract_pdf_text(body)
    if body.startswith(b'PK') or '.docx' in low or '.odt' in low:
        extension = '.odt' if '.odt' in low or 'opendocument' in kind else '.docx'
        return extract_office_text(body, extension)
    if kind.startswith("image/") or any(low.endswith(ext) for ext in IMAGE_EXTS):
        return extract_image_text(body, language="slk+eng")[:2]
    return None, 'unsupported_or_unknown_document_format'
def load_json(path, default):
    if not path.exists():
        return default
    return json.loads(path.read_text(encoding="utf-8"))

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--apply", action="store_true",
                        help="Persist approved pilot results to state and item JSON files.")
    parser.add_argument("--self-test", action="store_true",
                        help="Run offline parser and filter tests without contacting the municipality.")
    parser.add_argument("--max-sources", type=int, default=0,
                        help="Check only the first N configured pages; diagnostic runs stay incomplete and cannot update baseline.")
    args = parser.parse_args()
    if args.max_sources < 0:
        parser.error("--max-sources must be zero (all sources) or a positive integer.")
    if args.self_test:
        sample = '<html><head><title>Test stránka</title></head><body><nav>Ignorovať menu</nav><main><h1>VZN 2/2026</h1><p>15. 12. 2026 <a href="/download_file_f.php?id=123">Stiahnuť</a></p></main></body></html>'
        test_parser = PageParser()
        test_parser.feed(sample)
        assert test_parser.title == "Test stránka"
        assert "Ignorovať menu" not in " ".join(test_parser.text_parts)
        assert len(test_parser.links) == 1
        context = test_parser.links[0]["context_before"]
        assert "VZN 2/2026" in context
        assert date_hint(context) == "2026-12-15T00:00:00Z"
        assert classify_attachment("VZN 2/2026", {"priority":"high"}) == "extract"
        assert classify_attachment("2027_priloha_navrh.pdf", {"id":"rozpocet"}) == "extract"
        assert classify_attachment("dovodova-sprava-2027.pdf", {"id":"rozpocet"}) == "extract"
        assert classify_attachment("Prasnost-CLL.pdf", {"id":"oznamy"}) == "extract"
        assert classify_attachment("List-otazky-Lietavska-Lucka.pdf", {"id":"oznamy","priority":"high"}) == "extract"
        assert classify_attachment("Statut obce Lietavska Lucka.pdf", {"id":"dokumenty_obce","priority":"normal"}) == "skip"
        assert classify_attachment("Ako postupovať pri vzniku požiaru.pdf", {"id":"uradna_tabula"}) == "skip"
        assert has_extracted_text({"content_status":"text_extracted","text":"Obsah dokumentu"})
        assert not has_extracted_text({"content_status":"text_extracted","text":""})
        assert not has_extracted_text({"content_status":"text_extracted","text":"   "})
        assert not has_extracted_text({"content_status":"link_only","text":"Obsah dokumentu"})
        assert extraction_failure_reason({"notes":["Extrakcia zatiaľ nevykonaná: limit 20"]}) == "Extrakcia zatiaľ nevykonaná: limit 20"
        assert clear_extraction_failure_notes(["Odkaz objavený v sekcii.", "Text sa nezískal: 200."]) == ["Odkaz objavený v sekcii."]
        for ext, member, xml in (
            (".docx", "word/document.xml", b'<w:document xmlns:w="urn:w"><w:body><w:p><w:r><w:t>Test DOCX text</w:t></w:r></w:p></w:body></w:document>'),
            (".odt", "content.xml", b'<office:document-content xmlns:office="urn:o" xmlns:text="urn:t"><text:p>Test ODT text</text:p></office:document-content>')
        ):
            buffer = io.BytesIO()
            with zipfile.ZipFile(buffer, "w") as archive:
                archive.writestr(member, xml)
            extracted, method = extract_office_text(buffer.getvalue(), ext)
            assert extracted and "Test" in extracted and method in ("docx_xml", "odt_xml")
        assert is_usable_text("Toto je dostatočne dlhý slovenský text na test.")
        assert not is_usable_text("")
        assert not is_usable_text("123 !!! ###")
        assert len(sha("test")) == 64
        print("SELF-TEST OK: parser, filters, PDF/DOCX/ODT extraction, validation and SHA-256.")
        return
    cfg = json.loads(CONFIG.read_text(encoding="utf-8"))
    policy = cfg["policy"]
    timeout = int(policy.get("timeout_seconds", 35))
    delay = float(policy.get("request_delay_seconds", 0.4))
    max_documents = int(policy.get("max_document_downloads_per_run", policy.get("max_pdf_downloads_per_run", 12)))
    max_document_bytes = int(policy.get("max_pdf_bytes", 15_000_000))
    now = utcnow()
    old_state = load_json(STATE, {"schema_version": "1.0", "items": {}})
    old_items = old_state.get("items", {})
    observed = {}
    analysis_records = []
    page_results = []
    candidate_links = []
    documents_downloaded = 0
    document_attempts = 0
    rate_limited = False

    selected_sources = cfg["sources"][:args.max_sources] if args.max_sources else cfg["sources"]
    for source in selected_sources:
        if rate_limited:
            page_results.append({"source_id": source["id"], "title": source["title"],
                "url": source["url"], "status": "not_attempted_rate_limit",
                "http_status": None, "content_type": "",
                "error": "Predchádzajúca požiadavka dostala HTTP 429; ďalšie požiadavky boli zastavené."})
            continue
        result = fetch(source["url"], timeout)
        cap = is_captcha(result)
        if cap:
            status = "hcaptcha"
        elif result["ok"] and "html" in result["content_type"].lower():
            status = "html_ok"
        else:
            status = "source_error"
        page_record = {
            "source_id": source["id"], "title": source["title"], "url": source["url"],
            "status": status, "http_status": result["status"],
            "content_type": result["content_type"], "error": result.get("error")
        }
        page_results.append(page_record)
        print(f"PAGE {source['id']}: {status} HTTP={result['status']}", flush=True)
        if result.get("status") == 429:
            rate_limited = True
            page_record["retry_after"] = result.get("retry_after")
            print("RATE LIMIT: HTTP 429; stopping requests to protect the source.", flush=True)
        if status != "html_ok":
            time.sleep(delay)
            continue

        decoded = result["body"].decode("utf-8", "replace")
        parser_html = PageParser()
        parser_html.feed(decoded)
        page_text = norm(" ".join(parser_html.text_parts))
        pid = item_id(source["id"], source["url"])
        prev = old_items.get(pid, {})
        previous_path = ITEM_DIR / f"{pid}.json"
        previous_record = load_json(previous_path, {}) if previous_path.exists() else {}
        previous_text = previous_record.get("text") or ""
        page_item = {
            "schema_version": "1.0", "item_id": pid, "source": "official_site",
            "record_type": "web_page", "category": source["category"],
            "title": parser_html.title or source["title"], "source_url": source["url"],
            "canonical_url": source["url"], "first_seen_at": prev.get("first_seen_at", now),
            "last_seen_at": now, "source_status": "available",
            "content_status": "text_extracted" if page_text else "extraction_failed",
            "content_type": result["content_type"], "text_sha256": sha(page_text) if page_text else None,
            "text": page_text if policy.get("store_full_page_text", True) else None,
            "extraction_method": "html", "extracted_at": now,
            "importance": source["priority"], "change": {"kind": "unchanged", "detected_at": now}
        }
        if not prev:
            page_item["change"]["kind"] = "new"
        elif prev.get("text_sha256") != page_item["text_sha256"]:
            page_item["change"]["kind"] = "content_changed"
            page_item["change"]["previous_text_sha256"] = prev.get("text_sha256")
            if previous_text and page_text:
                analysis_records.append(analysis_record(
                    source="official_site", item_id=pid, title=page_item["title"],
                    url=source["url"], category=source["category"],
                    before=previous_text, after=page_text, changed_at=now
                ))
        observed[pid] = page_item

        for link in parser_html.links:
            label = norm(link["text"] or link["title_attr"])
            context = norm(link.get("context_before", ""))
            if not label or label.lower() in SKIP_LABELS or len(label) < 8:
                label = context[-180:]
            absolute = urljoin(source["url"], link["href"])
            parsed = urlparse(absolute)
            if parsed.scheme not in ("http", "https") or parsed.hostname not in ("www.lietavskalucka.sk", "lietavskalucka.sk"):
                continue
            path = parsed.path.lower()
            is_download = "download_file_f.php" in path
            is_doc = path.endswith(ATTACHMENT_EXTS)
            if not (is_download or is_doc):
                continue
            classification_text = " ".join((label, context, link.get("title_attr", "")))
            decision = classify_attachment(classification_text, source)
            if decision == "skip":
                continue
            url = absolute
            did = item_id(source["id"], url)
            old_summary = old_items.get(did, {})
            old_path = ITEM_DIR / f"{did}.json"
            old_record = load_json(old_path, {}) if old_path.exists() else {}
            # The state index is intentionally compact; the item JSON is the source of full text.
            # Merge the full item record so a skipped download cannot replace it with a text-less summary.
            old = {**old_summary, **old_record}
            # Preserve previously fetched/extracted content when no new download is needed.
            # Rebuilding this record from link_only defaults would erase the stored PDF text.
            doc = {
                **old,
                "schema_version": "1.0", "item_id": did, "source": "official_site",
                "record_type": source["record_type"], "category": source["category"],
                "title": old.get("title") or label or f"Príloha zo sekcie {source['title']}",
                "source_url": url, "canonical_url": url, "discovered_on": source["url"],
                "published_at": old.get("published_at") or date_hint(context + " " + label),
                "first_seen_at": old.get("first_seen_at", now), "last_seen_at": now,
                "source_status": "available",
                "content_status": old.get("content_status", "link_only"),
                "content_type": old.get("content_type"), "source_sha256": old.get("source_sha256"),
                "text_sha256": old.get("text_sha256"), "text": old.get("text"),
                "extraction_method": old.get("extraction_method"), "extracted_at": old.get("extracted_at"),
                "importance": "high" if decision == "extract" else "normal",
                "notes": old.get("notes") or [f"Odkaz objavený v sekcii {source['title']}."]
            }
            if has_extracted_text(doc):
                doc["notes"] = clear_extraction_failure_notes(doc.get("notes"))
            download_attempted = False
            if decision == "extract" and not has_extracted_text(old) and document_attempts < max_documents and (path.endswith(ATTACHMENT_EXTS) or is_download):
                download_attempted = True
                document_attempts += 1
                download = fetch(url, timeout, max_bytes=max_document_bytes, referer=source["url"])
                if download["ok"] and not is_captcha(download):
                    documents_downloaded += 1
                    text, method = extract_attachment_text(download["body"], doc["title"], download["content_type"])
                    doc["content_type"] = download["content_type"] or doc.get("content_type")
                    doc["source_sha256"] = hashlib.sha256(download["body"]).hexdigest()
                    if text:
                        doc["notes"] = clear_extraction_failure_notes(doc.get("notes"))
                        doc["text"] = text
                        doc["text_sha256"] = sha(norm(text))
                        doc["content_status"] = "text_partial" if method.endswith("_partial") else "text_extracted"
                        doc["extraction_method"] = method
                        doc["extracted_at"] = now
                        if doc["content_status"] == "text_partial":
                            doc["notes"].append("Extrakcia: OCR alebo natívna extrakcia poskytla iba čiastočný text; dokument sa skúsi spracovať znova.")
                    else:
                        doc["content_status"] = "extraction_failed"
                        doc["text"] = None
                        doc["text_sha256"] = None
                        doc["extraction_method"] = method
                        doc["notes"].append("Extrakcia: " + method)
                elif is_captcha(download):
                    doc["content_status"] = "extraction_failed"
                    doc["text"] = None
                    doc["text_sha256"] = None
                    doc["extraction_method"] = "blocked_by_hcaptcha"
                    doc["notes"].append("Extrakcia zlyhala: originál pri bežnom GET vrátil hCaptcha; nebola vykonaná žiadna interakcia.")
                else:
                    doc["content_status"] = "extraction_failed"
                    doc["text"] = None
                    doc["text_sha256"] = None
                    doc["extraction_method"] = "download_failed"
                    doc["notes"].append(f"Text sa nezískal: {download.get('error') or download['status']}.")
            elif decision == "extract" and not has_extracted_text(old) and (path.endswith(DOC_EXTS) or is_download):
                doc["content_status"] = "extraction_failed"
                doc["text"] = None
                doc["text_sha256"] = None
                doc["notes"].append(f"Extrakcia zatiaľ nevykonaná: dosiahnutý limit {max_documents} dokumentov za jeden beh; skúsi sa pri ďalšej kontrole.")
            observed.setdefault(did, doc)
            candidate_links.append({
                "item_id": did, "source_id": source["id"], "title": doc["title"],
                "url": url, "decision": decision, "content_status": doc["content_status"],
                "download_attempted": download_attempted
            })
        time.sleep(delay)

    all_pages_ok = bool(page_results) and len(page_results) == len(cfg["sources"]) and len(selected_sources) == len(cfg["sources"]) and all(x["status"] == "html_ok" for x in page_results)
    changes = []
    for iid, item in observed.items():
        prev = old_items.get(iid)
        kind = item.get("change", {}).get("kind", "new") if item["record_type"] == "web_page" else ("new" if not prev else "unchanged")
        if prev and item["record_type"] != "web_page":
            item["first_seen_at"] = prev.get("first_seen_at", now)
            item["change"] = {"kind": "unchanged", "detected_at": now}
            if prev.get("text_sha256") and prev.get("text_sha256") != item.get("text_sha256") and item.get("text_sha256"):
                item["change"] = {"kind": "content_changed", "detected_at": now,
                                  "previous_text_sha256": prev.get("text_sha256")}
                kind = "content_changed"
        if not prev:
            item.setdefault("change", {"kind": "new", "detected_at": now})
        if not prev or item.get("change", {}).get("kind") != "unchanged":
            changes.append({"item_id": iid, "title": item["title"], "url": item["source_url"],
                            "record_type": item["record_type"], "kind": item["change"]["kind"]})

    # A disappearance is meaningful only after every configured page was fetched.
    # Keep removed entries in the registry as tombstones so they are reported once,
    # remain auditable, and can be marked available again if they reappear.
    removed = []
    if all_pages_ok and STATE.exists():
        for iid, prev in old_items.items():
            if iid not in observed and prev.get("source_status") != "removed":
                removed.append({
                    "item_id": iid,
                    "title": prev.get("title") or iid,
                    "url": prev.get("source_url", ""),
                    "record_type": prev.get("record_type", "unknown"),
                    "kind": "removed"
                })
        changes.extend(removed)

    report = {
        "checked_at_utc": now, "runner_expected": "H96 Max X3 home runner",
        "mode": "apply" if args.apply else "dry_run",
        "policy": {"original_files_persisted": False, "max_document_downloads": max_documents,
                   "document_download_attempts": document_attempts, "document_downloads_succeeded": documents_downloaded,
                   "ocr_enabled": True, "ocr_engine": "tesseract", "ocr_language": "slk+eng", "ocr_policy": "native_text_first_then_tesseract_fallback"},
        "rate_limited": rate_limited,
        "sources_configured": len(cfg["sources"]),
        "sources_selected": len(selected_sources),
        "sources_attempted": sum(x["status"] != "not_attempted_rate_limit" for x in page_results),
        "sources_checked": sum(x["status"] != "not_attempted_rate_limit" for x in page_results),
        "sources_ok": sum(x["status"] == "html_ok" for x in page_results),
        "sources_failed": [x for x in page_results if x["status"] != "html_ok"],
        "pages_with_text": sum(x["record_type"] == "web_page" and x["content_status"] == "text_extracted" for x in observed.values()),
        "candidate_attachments": len(candidate_links),
        "attachment_candidates": candidate_links,
        "extraction_failures": [{"item_id": x["item_id"], "title": x["title"], "url": x["url"], "status": x["content_status"], "reason": extraction_failure_reason(observed.get(x["item_id"], {}))} for x in candidate_links if x["decision"] == "extract" and not has_extracted_text(observed.get(x["item_id"], {}))],
        "items_observed": len(observed), "changes_detected": changes,
        "text_diffs_created": len(analysis_records),
        "items_removed": len(removed),
        "baseline_active": STATE.exists(),
        "baseline_item_count": sum(1 for x in old_items.values() if x.get("source_status") != "removed"),
        "complete": all_pages_ok,
        "pages": page_results
    }
    REPORT.parent.mkdir(parents=True, exist_ok=True)
    REPORT.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({k: report[k] for k in ("mode","sources_configured","sources_attempted","sources_ok","sources_failed","pages_with_text","candidate_attachments","items_observed","changes_detected","complete")}, ensure_ascii=False), flush=True)

    if args.apply:
        # Do not advance baseline when any source failed or returned a challenge.
        if not all_pages_ok:
            raise SystemExit("Neúplný zber: baseline sa neposunul.")
        ITEM_DIR.mkdir(parents=True, exist_ok=True)
        STATE.parent.mkdir(parents=True, exist_ok=True)
        HISTORY.parent.mkdir(parents=True, exist_ok=True)
        HISTORY.touch(exist_ok=True)
        first_run = not STATE.exists()
        registry = dict(old_items)
        # Mark missing entries as removed only after a complete source scan.
        for change in removed:
            old_entry = dict(registry.get(change["item_id"], {}))
            old_entry["source_status"] = "removed"
            old_entry["removed_at"] = now
            registry[change["item_id"]] = old_entry
        if first_run:
            # First complete application is a silent baseline, never a batch of new alerts.
            for item in observed.values():
                item["change"] = {"kind": "baseline", "detected_at": now}
            report["changes_detected"] = []
            report["baseline_initialized"] = True
            report["baseline_items_initialized"] = len(observed)
        else:
            report["baseline_initialized"] = False
        for iid, item in observed.items():
            registry[iid] = {k: item.get(k) for k in ("item_id","source_url","title","first_seen_at","last_seen_at","text_sha256","content_status","record_type","category")}
            registry[iid]["source_status"] = "available"
            registry[iid].pop("removed_at", None)
            (ITEM_DIR / f"{iid}.json").write_text(json.dumps(item, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        STATE.write_text(json.dumps({"schema_version":"1.1","updated_at":now,"items":registry},ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
        if not first_run and analysis_records:
            pending_path = Path("state/change_analysis_pending.json")
            pending_path.parent.mkdir(parents=True, exist_ok=True)
            existing = load_json(pending_path, {"schema_version":"1.0","records":[]})
            existing_records = existing.get("records", [])
            existing_keys = {(x.get("item_id"), x.get("changed_at")) for x in existing_records}
            existing_records.extend(x for x in analysis_records if (x.get("item_id"), x.get("changed_at")) not in existing_keys)
            existing["records"] = existing_records[-200:]
            existing["generated_at"] = now
            pending_path.write_text(json.dumps(existing, ensure_ascii=False, indent=2)+"\n", encoding="utf-8")
        report["text_diffs_created"] = len(analysis_records)
        report["baseline_active"] = True
        report["baseline_item_count"] = sum(1 for x in registry.values() if x.get("source_status") != "removed")
        report["baseline_removed_count"] = sum(1 for x in registry.values() if x.get("source_status") == "removed")
        LATEST.parent.mkdir(parents=True, exist_ok=True)
        LATEST.write_text(json.dumps(report,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
        REPORT.write_text(json.dumps(report,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
        if not first_run and changes:
            with HISTORY.open("a",encoding="utf-8") as fh:
                for change in changes:
                    fh.write(json.dumps({"detected_at":now,**change},ensure_ascii=False)+"\n")
        print("BASELINE " + ("initialized" if first_run else "updated"), flush=True)
    if rate_limited:
        raise SystemExit("HTTP 429: zdroj obmedzil požiadavky; ďalšie URL sa v tomto behu nekontaktovali.")
    if not report["complete"]:
        raise SystemExit(1)

if __name__ == "__main__":
    main()
