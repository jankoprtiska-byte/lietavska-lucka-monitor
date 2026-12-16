#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Zber dokumentov z archívu zasadnutí OZ Lietavská Lúčka.

Príklady:
  python zasadnutia_pdf.py --roky 2026
  python zasadnutia_pdf.py --roky 2026 --stiahni

Výstupy: odkazy.csv, odkazy.txt, zasadnutia_stav.json.
Python 3.8+, bez externých balíkov.
"""
import argparse
import csv
import json
import re
import time
from datetime import datetime
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urljoin, urlparse, urldefrag, unquote
from urllib.request import Request, urlopen

WEB = "https://www.lietavskalucka.sk/"
START = urljoin(WEB, "zasadnutie.html")
MODULE = "/mid/191663/"
PAUSE = 0.5
TIMEOUT = 40
RETRIES = 3

CATEGORY_NAMES = {
    "1": "pozvanka",
    "2": "uznesenia",
    "3": "kategoria_3",
    "4": "dochadzka",
    "5": "zapisnica",
}
EXTENSIONS = r"pdf|docx?|xlsx?|rtf|odt|ods|zip|jpe?g|png|tiff?"
ATTACHMENT_RE = re.compile(
    r"(?:download_file\w*\.php|e_download\.php|download\.php)"
    r"|\.(" + EXTENSIONS + r")(?:$|[?#])",
    re.I,
)
YEAR_RE = re.compile(r"/ma0/(\d{4})/")
MEETING_RE = re.compile(r"/(\d{4}-\d{2}-\d{2})-[^/]*zasadnutie", re.I)
CATEGORY_RE = re.compile(r"/ma2/(\d+)/")


class LinkParser(HTMLParser):
    def __init__(self, base_url):
        super().__init__(convert_charrefs=True)
        self.base_url = base_url
        self.links = []
        self.current = None

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == "base" and attrs.get("href"):
            self.base_url = urljoin(self.base_url, attrs["href"])
        elif tag == "a" and attrs.get("href"):
            if self.current:
                self._finish()
            self.current = {
                "href": attrs["href"].strip(),
                "title": attrs.get("title", "").strip(),
                "text": [],
            }

    def handle_data(self, data):
        if self.current is not None:
            self.current["text"].append(data)

    def handle_endtag(self, tag):
        if tag == "a" and self.current:
            self._finish()

    def _finish(self):
        item = self.current
        href = urldefrag(urljoin(self.base_url, item["href"]))[0]
        self.links.append({
            "url": href,
            "title": item["title"],
            "text": " ".join(" ".join(item["text"]).split()),
        })
        self.current = None


def fetch(url):
    last_error = None
    for attempt in range(RETRIES):
        try:
            req = Request(url, headers={
                "User-Agent": "Mozilla/5.0 (compatible; CouncilArchiveAudit/1.0)",
                "Accept": "text/html,application/pdf,application/octet-stream,*/*",
                "Accept-Language": "sk,en;q=0.8",
            })
            with urlopen(req, timeout=TIMEOUT) as response:
                return response.headers, response.read(), response.geturl()
        except Exception as exc:
            last_error = exc
            if attempt + 1 < RETRIES:
                time.sleep(2 + attempt * 3)
    raise last_error


def is_official_module_url(url):
    parsed = urlparse(url)
    return (
        parsed.scheme in ("http", "https")
        and parsed.netloc.lower() in ("www.lietavskalucka.sk", "lietavskalucka.sk")
        and MODULE in parsed.path
    )


def page_kind(url):
    if CATEGORY_RE.search(url):
        return "category"
    if MEETING_RE.search(url):
        return "meeting"
    if YEAR_RE.search(url):
        return "year"
    if url.rstrip("/") == START.rstrip("/"):
        return "archive"
    return "other"


def year_of(url):
    match = YEAR_RE.search(url)
    return int(match.group(1)) if match else None


def meeting_date(url):
    match = MEETING_RE.search(url)
    return match.group(1) if match else "bez_datumu"


def category_of(url):
    match = CATEGORY_RE.search(url)
    if not match:
        return "nezaradene"
    number = match.group(1)
    return CATEGORY_NAMES.get(number, "kategoria_" + number)


def is_attachment(url):
    parsed = urlparse(url)
    candidate = parsed.path + (("?" + parsed.query) if parsed.query else "")
    return bool(ATTACHMENT_RE.search(candidate))


def safe_filename(value):
    value = unquote(value or "").strip()
    value = re.sub(r'[\\/:*?"<>|\r\n\t]+', "_", value)
    value = re.sub(r"\s+", "_", value)
    return value.strip("._ ")[:180]


def filename_from(link):
    for candidate in (link.get("title"), link.get("text")):
        candidate = unquote(candidate or "")
        match = re.search(
            r"([^/\\<>:\"|?*]+\.(?:" + EXTENSIONS + r"))\b",
            candidate,
            re.I,
        )
        if match:
            return safe_filename(match.group(1))
    parsed = urlparse(link["url"])
    ident = re.search(r"[?&]id=(\d+)", parsed.query)
    suffix = Path(parsed.path).suffix
    fallback_suffix = ".pdf" if parsed.path.lower().endswith((".php", ".php/")) else (suffix or ".bin")
    return safe_filename("dokument_" + (ident.group(1) if ident else "bez_id") + fallback_suffix)


def looks_like_captcha(final_url, body):
    if urlparse(final_url).path.lower().startswith("/verify"):
        return True
    sample = body[:50000].decode("utf-8", "ignore").lower()
    return any(marker in sample for marker in (
        "hcaptcha", "captcha", "bezpečnostné overenie",
        "security verification", "checking your browser",
    ))


def write_json_atomic(path, data):
    tmp = Path(str(path) + ".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    tmp.replace(path)


def crawl(years):
    queue = [(START, "archive", "")]
    visited = set()
    pages = []
    errors = []
    docs = {}

    state = {
        "started_at": datetime.utcnow().isoformat() + "Z",
        "requested_years": sorted(years),
        "complete": False,
        "pages": pages,
        "documents": [],
        "errors": errors,
    }

    while queue:
        url, kind, category = queue.pop(0)
        if url in visited:
            continue
        visited.add(url)
        print("[{}] {} {}".format(len(visited), kind, url), flush=True)

        page_record = {"url": url, "kind": kind, "status": "started"}
        try:
            headers, body, final_url = fetch(url)
            if looks_like_captcha(final_url, body):
                raise RuntimeError("hCaptcha / bezpečnostné overenie: " + final_url)
            content_type = headers.get_content_type().lower()
            if "html" not in content_type and not body.lstrip().lower().startswith((b"<!doctype html", b"<html")):
                raise RuntimeError("Stránka nevrátila HTML: " + content_type)

            parser = LinkParser(final_url)
            parser.feed(body.decode("utf-8", "replace"))
            page_record.update({
                "status": "ok",
                "final_url": final_url,
                "links": len(parser.links),
            })

            current_date = meeting_date(url)

            for link in parser.links:
                target = link["url"]

                if is_attachment(target):
                    doc_category = category or category_of(url)
                    docs.setdefault(target, {
                        "date": current_date,
                        "year": year_of(url),
                        "category": doc_category,
                        "filename": filename_from(link),
                        "source_page": url,
                        "link_text": link["text"],
                        "title_attribute": link["title"],
                        "download_status": "not_requested",
                    })
                    continue

                if not is_official_module_url(target):
                    continue

                target_kind = page_kind(target)
                target_year = year_of(target)

                if target_year is not None and target_year not in years:
                    continue

                allowed = {
                    "archive": {"year"},
                    "year": {"meeting"},
                    "meeting": {"category"},
                    "category": set(),
                }
                if target_kind in allowed.get(kind, set()) and target not in visited:
                    queue.append((
                        target,
                        target_kind,
                        category_of(target) if target_kind == "category" else "",
                    ))

        except Exception as exc:
            page_record.update({"status": "error", "error": str(exc)})
            errors.append({"url": url, "error": str(exc)})
            print("  CHYBA:", exc, flush=True)

        pages.append(page_record)
        state["documents"] = list(docs.values())
        state["page_count"] = len(pages)
        state["document_count"] = len(docs)
        state["error_count"] = len(errors)
        write_json_atomic("zasadnutia_stav.json", state)
        time.sleep(PAUSE)

    found_years = {
        year_of(p["url"]) for p in pages
        if p["kind"] == "year" and p["status"] == "ok"
    }
    missing_years = sorted(years - found_years)
    state.update({
        "finished_at": datetime.utcnow().isoformat() + "Z",
        "page_count": len(pages),
        "document_count": len(docs),
        "error_count": len(errors),
        "missing_year_pages": missing_years,
        "complete": len(errors) == 0 and len(missing_years) == 0,
    })
    write_json_atomic("zasadnutia_stav.json", state)
    return docs, state


def download_documents(docs):
    errors = []
    for index, (url, doc) in enumerate(docs.items(), 1):
        filename = doc["filename"]
        path = Path("zasadnutia") / doc["date"] / filename
        if path.exists() and path.stat().st_size:
            doc["download_status"] = "already_exists"
            doc["local_path"] = str(path)
            continue

        print("[{}/{}] sťahujem {}".format(index, len(docs), url), flush=True)
        try:
            headers, body, final_url = fetch(url)
            if looks_like_captcha(final_url, body):
                raise RuntimeError("Server vrátil hCaptcha")
            content_type = headers.get_content_type().lower()
            if not body:
                raise RuntimeError("Prázdna odpoveď servera")
            if body.lstrip().lower().startswith((b"<!doctype html", b"<html")) or "html" in content_type:
                raise RuntimeError("HTML namiesto dokumentu")
            if filename.lower().endswith(".pdf") and not body.startswith(b"%PDF-"):
                raise RuntimeError("Chýba PDF hlavička %PDF-")
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(body)
            doc.update({
                "download_status": "downloaded",
                "local_path": str(path),
                "bytes": len(body),
            })
        except Exception as exc:
            doc.update({"download_status": "error", "download_error": str(exc)})
            errors.append({"url": url, "error": str(exc)})
        time.sleep(PAUSE)
    return errors


def write_outputs(docs, state, download_errors):
    ordered = sorted(
        docs.items(),
        key=lambda item: (item[1]["date"], item[1]["category"], item[1]["filename"]),
        reverse=True,
    )
    with open("odkazy.csv", "w", newline="", encoding="utf-8-sig") as handle:
        writer = csv.writer(handle, delimiter=";")
        writer.writerow([
            "datum", "rok", "kategoria", "subor", "url",
            "zdrojova_stranka", "stav_stiahnutia",
        ])
        for url, doc in ordered:
            writer.writerow([
                doc["date"], doc["year"], doc["category"],
                doc["filename"], url, doc["source_page"],
                doc["download_status"],
            ])

    Path("odkazy.txt").write_text(
        "".join(url + "\n" for url, _ in ordered),
        encoding="utf-8",
    )

    state["documents"] = list(docs.values())
    state["download_errors"] = download_errors
    state["download_error_count"] = len(download_errors)
    state["complete"] = (
        state.get("complete", False) and len(download_errors) == 0
    )
    state["finished_at"] = datetime.utcnow().isoformat() + "Z"
    write_json_atomic("zasadnutia_stav.json", state)


def main():
    parser = argparse.ArgumentParser(description="Archív zasadnutí Lietavská Lúčka")
    parser.add_argument("--roky", nargs="+", type=int, help="Napr. --roky 2026")
    parser.add_argument("--stiahni", action="store_true", help="Stiahne nájdené prílohy")
    args = parser.parse_args()

    current_year = datetime.now().year
    years = set(args.roky) if args.roky else set(range(2026, current_year + 1))

    print("Roky:", sorted(years))
    docs, state = crawl(years)

    download_errors = []
    if args.stiahni:
        download_errors = download_documents(docs)

    write_outputs(docs, state, download_errors)

    print("\nVÝSLEDOK")
    print("Navštívené stránky:", state["page_count"])
    print("Nájdené dokumenty:", len(docs))
    print("Chyby stránok:", state["error_count"])
    print("Chyby sťahovania:", len(download_errors))
    print("Chýbajúce ročné archívy:", state.get("missing_year_pages", []))
    print("Kompletný výsledok:", "ÁNO" if state["complete"] else "NIE")
    print("Výstupy: odkazy.csv, odkazy.txt, zasadnutia_stav.json")


if __name__ == "__main__":
    main()
