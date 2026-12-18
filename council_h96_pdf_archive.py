#!/usr/bin/env python3
"""Download official 2026 council PDFs on H96 and commit one ZIP via Contents API.

The script opens each official meeting item page, then downloads its PDF with the
same cookie jar and Referer. It never solves or bypasses CAPTCHA.
"""
import base64
import hashlib
import io
import json
import os
import time
import zipfile
from http.cookiejar import CookieJar
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request, build_opener, HTTPCookieProcessor

ROOT = Path(__file__).resolve().parent
MANIFEST = ROOT / "data/council_2026_seed.json"
REPORT = ROOT / "diagnostics/council_2026_pdf_download_report.json"
REPO = os.environ.get("GITHUB_REPOSITORY", "jankoprtiska-byte/lietavska-lucka-monitor")
TOKEN = os.environ.get("GITHUB_TOKEN")
BRANCH = os.environ.get("GITHUB_REF_NAME", "main")
API = "https://api.github.com"
ZIP_PATH = "data/council_2026_pdfs_2026.zip"
UA = "Lietavska-Lucka-Council-Archive/2.1 (+official public document retrieval)"
web = build_opener(HTTPCookieProcessor(CookieJar()))

def web_get(url, referer=None):
    headers = {"User-Agent": UA, "Accept": "application/pdf,text/html,*/*"}
    if referer:
        headers["Referer"] = referer
    req = Request(url, headers=headers)
    with web.open(req, timeout=60) as response:
        body = response.read(100_000_000)
        return response.status, response.geturl(), response.headers.get("Content-Type", ""), body

def api(method, path, payload=None):
    data = None if payload is None else json.dumps(payload, ensure_ascii=False).encode("utf-8")
    headers = {
        "User-Agent": UA, "Accept": "application/vnd.github+json",
        "Authorization": f"Bearer {TOKEN}", "X-GitHub-Api-Version": "2022-11-28",
    }
    if data is not None:
        headers["Content-Type"] = "application/json"
    req = Request(API + path, data=data, headers=headers, method=method)
    try:
        with web.open(req, timeout=90) as response:
            raw = response.read()
            return json.loads(raw.decode("utf-8")) if raw else {}
    except HTTPError as e:
        detail = e.read(5000).decode("utf-8", errors="replace")
        if e.code == 404:
            return {"_http_status": 404, "message": detail}
        raise RuntimeError(f"GitHub API {method} {path}: HTTP {e.code}: {detail}") from e

def put_file(path, raw_bytes, message):
    existing = api("GET", f"/repos/{REPO}/contents/{path}?ref={BRANCH}")
    payload = {
        "message": message,
        "content": base64.b64encode(raw_bytes).decode("ascii"),
        "branch": BRANCH,
    }
    if existing.get("sha"):
        payload["sha"] = existing["sha"]
    return api("PUT", f"/repos/{REPO}/contents/{path}", payload)

def main():
    if not TOKEN:
        raise SystemExit("GITHUB_TOKEN is required.")
    data = json.loads(MANIFEST.read_text(encoding="utf-8"))
    stamp = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    files, results = [], []
    expected = sum(len(m["items"]) for m in data["meetings"])
    for meeting in data["meetings"]:
        for item in meeting["items"]:
            page_url, pdf_url = item.get("item_page"), item.get("url")
            if not page_url or not pdf_url or not item.get("filename"):
                raise RuntimeError(f"Missing URL or filename: {meeting['date']} {item.get('type')}")
            status, final_url, ctype, page = web_get(page_url)
            if status != 200 or "/verify" in final_url.lower() or b"hcaptcha" in page[:200000].lower():
                raise RuntimeError(f"Meeting item page blocked by verification: {page_url} -> {final_url}")
            status, final_url, ctype, raw = web_get(pdf_url, referer=page_url)
            if status != 200 or not raw.startswith(b"%PDF-") or "pdf" not in ctype.lower():
                raise RuntimeError(
                    f"Not a verified PDF: {pdf_url}; status={status}; final={final_url}; "
                    f"content-type={ctype}; bytes={len(raw)}"
                )
            member = f"{meeting['date']}/{item['filename']}"
            sha256 = hashlib.sha256(raw).hexdigest()
            item.update({
                "binary_archive_path": ZIP_PATH,
                "binary_archive_member": member,
                "binary_sha256": sha256,
                "binary_bytes": len(raw),
                "binary_archive_status": "stored_in_git_zip",
                "binary_archive_checked_at_utc": stamp,
            })
            files.append((member, raw))
            results.append({
                "meeting_date": meeting["date"], "document_type": item["type"],
                "filename": item["filename"], "archive_member": member,
                "source_url": pdf_url, "http_status": status,
                "content_type": ctype, "bytes": len(raw), "sha256": sha256,
                "pdf_signature_verified": True,
            })
            print(f"PDF_OK {meeting['date']} {item['type']} {len(raw)} bytes {sha256}", flush=True)
            time.sleep(0.25)

    if len(files) != expected:
        raise RuntimeError(f"Expected {expected} PDFs, downloaded {len(files)}.")
    total_bytes = sum(len(raw) for _, raw in files)
    zip_buffer = io.BytesIO()
    with zipfile.ZipFile(zip_buffer, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as z:
        for member, raw in files:
            z.writestr(member, raw)
    zip_bytes = zip_buffer.getvalue()
    zip_sha256 = hashlib.sha256(zip_bytes).hexdigest()

    data["pdf_binary_archive_complete"] = True
    data["pdf_binary_archive_checked_at_utc"] = stamp
    data["pdf_binary_archive_documents"] = len(files)
    data["pdf_binary_archive_total_bytes"] = total_bytes
    data["pdf_binary_archive_zip_bytes"] = len(zip_bytes)
    data["pdf_binary_archive_zip_sha256"] = zip_sha256
    data["pdf_binary_archive_path"] = ZIP_PATH
    data["source"]["note"] = (
        f"Updated {stamp}: all {len(files)} official 2026 council PDFs were downloaded "
        "from the H96 home runner, verified by PDF signature and SHA-256, and stored "
        f"in {ZIP_PATH}. Text extraction is a separate completion stage."
    )

    REPORT.parent.mkdir(parents=True, exist_ok=True)
    report = {
        "checked_at_utc": stamp, "runner": "H96 Max X3 home runner",
        "source": "Official Lietavská Lúčka council meeting pages and linked PDFs",
        "expected_documents": expected, "downloaded_documents": len(files),
        "verified_pdf_documents": len(files), "failed_documents": 0,
        "total_pdf_bytes": total_bytes, "zip_bytes": len(zip_bytes),
        "zip_sha256": zip_sha256, "archive_path": ZIP_PATH,
        "complete": True, "documents": results,
    }
    REPORT.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    zip_result = put_file(
        ZIP_PATH, zip_bytes,
        f"Archive all {len(files)} original 2026 council PDFs ({total_bytes} bytes)"
    )
    seed_bytes = (json.dumps(data, ensure_ascii=False, indent=2) + "\n").encode("utf-8")
    seed_result = put_file(
        "data/council_2026_seed.json", seed_bytes,
        "Record verified binary archive of all 2026 council PDFs"
    )
    print(json.dumps({
        "complete": True, "downloaded_documents": len(files),
        "total_pdf_bytes": total_bytes, "zip_bytes": len(zip_bytes),
        "zip_sha256": zip_sha256,
        "zip_commit": zip_result.get("commit", {}).get("sha"),
        "manifest_commit": seed_result.get("commit", {}).get("sha"),
    }, ensure_ascii=False, indent=2), flush=True)

if __name__ == "__main__":
    main()
