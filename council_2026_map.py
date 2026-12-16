import json, re
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urljoin, urlparse
from playwright.sync_api import sync_playwright

BASE = "https://www.lietavskalucka.sk"
STARTS = [
    f"{BASE}/zasadnutie/mid/191663/ma0/2026/.html",
    f"{BASE}/zasadnutie/mid/191663/ma2/2/.html",
    f"{BASE}/dokumenty-0.html",
]
OUT = Path("diagnostics")
OUT.mkdir(exist_ok=True)
DOC_EXT = (".pdf",".doc",".docx",".xls",".xlsx",".ppt",".pptx",".odt",".ods",".rtf",".zip",".jpg",".jpeg",".png",".tif",".tiff")
DATE_RE = re.compile(r"2026[-./](?:0[1-9]|1[0-2])[-./](?:0[1-9]|[12]\d|3[01])|(?:0?[1-9]|[12]\d|3[01])[./](?:0?[1-9]|1[0-2])[./]2026")

def clean(s): return re.sub(r"\s+"," ",s or "").strip()
def same_host(u): return urlparse(u).netloc.lower().endswith("lietavskalucka.sk")
def is_doc(u):
    p=urlparse(u).path.lower()
    return p.endswith(DOC_EXT) or "download_file" in p or "download" in p

def read_page(browser,url):
    page=browser.new_page()
    try:
        resp=page.goto(url,wait_until="domcontentloaded",timeout=60000)
        page.wait_for_timeout(500)
        data=page.locator("body").inner_text(timeout=15000)
        links=page.locator("a[href]").evaluate_all("""els => els.map(a => ({text:(a.innerText||a.getAttribute('aria-label')||'').trim(),href:a.href}))""")
        return {"url":page.url,"status":resp.status if resp else None,"title":clean(page.title()),"text":clean(data),
                "links":[{"text":clean(x["text"]),"url":x["href"]} for x in links if x.get("href")]}
    finally: page.close()

def main():
    report={"checked_at_utc":datetime.now(timezone.utc).isoformat(),"year":2026,"scope":"official municipality council meeting archive 2026",
            "start_pages":[],"meetings":[],"errors":[],"complete":False}
    with sync_playwright() as p:
        browser=p.chromium.launch(headless=True)
        seen={}
        for u in STARTS:
            try:
                d=read_page(browser,u)
                report["start_pages"].append({"url":d["url"],"status":d["status"],"title":d["title"],"text_excerpt":d["text"][:6000],
                  "link_count":len(d["links"])})
                for a in d["links"]:
                    if not same_host(a["url"]): continue
                    if is_doc(a["url"]): continue
                    if DATE_RE.search(a["url"]+" "+a["text"]) or ("zasad" in (a["url"]+" "+a["text"]).lower() and "2026" in (a["url"]+" "+a["text"])):
                        seen.setdefault(a["url"],a["text"])
            except Exception as e: report["errors"].append({"url":u,"error":str(e)})
        # Follow candidate 2026 meeting pages; capture every document/file link and page text.
        for url,label in list(seen.items()):
            try:
                d=read_page(browser,url)
                docs=[a for a in d["links"] if is_doc(a["url"])]
                report["meetings"].append({"url":d["url"],"label":label,"status":d["status"],"title":d["title"],
                    "text_excerpt":d["text"][:12000],"document_count":len(docs),"documents":docs,
                    "other_internal_links":[a for a in d["links"] if same_host(a["url"]) and not is_doc(a["url"])][:100]})
            except Exception as e: report["errors"].append({"url":url,"error":str(e)})
        browser.close()
    report["meeting_count"]=len(report["meetings"])
    report["document_link_count"]=sum(x["document_count"] for x in report["meetings"])
    # A successful HTTP response from at least one archive entry point is not enough to claim completeness;
    # all discovered candidate meeting pages must also load without errors.
    report["complete"]=bool(report["start_pages"]) and not report["errors"] and bool(report["meetings"])
    (OUT/"council_2026_map.json").write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8")
    print(json.dumps({k:report[k] for k in ["complete","start_pages","meeting_count","document_link_count","errors"]},ensure_ascii=False,indent=2))
    if not report["complete"]: raise SystemExit("Mapovanie 2026 nie je úplné; skontroluj report.")
if __name__=="__main__": main()
