#!/usr/bin/env python3
"""Test the official archive -> meeting -> item -> PDF click path in a real browser."""
import json,re
from pathlib import Path
import fitz
from playwright.sync_api import sync_playwright, TimeoutError as PlaywrightTimeoutError

ROOT=Path(__file__).resolve().parent
OUT=ROOT/"diagnostics"
PDF_DIR=OUT/"council_chain_test_pdfs"
OUT.mkdir(exist_ok=True); PDF_DIR.mkdir(exist_ok=True)
ARCHIVE="https://www.lietavskalucka.sk/zasadnutie/mid/191663/ma0/2026/.html"
MEETING_TEXT="Zasadnutie zo dňa 9.2.2026"
ITEMS=["pozvánka","uznesenia","zápisnica"]

def main():
 results=[]
 with sync_playwright() as p:
  browser=p.chromium.launch(headless=True)
  context=browser.new_context(accept_downloads=True)
  page=context.new_page()
  try:
   home=page.goto("https://www.lietavskalucka.sk/",wait_until="domcontentloaded",timeout=60000)
   results.append({"step":"home","status":home.status if home else None,"url":page.url,"title":page.title()})
   nav=page.goto(ARCHIVE,wait_until="domcontentloaded",timeout=60000)
   results.append({"step":"archive","status":nav.status if nav else None,"url":page.url,"title":page.title(),"body_start":(page.locator("body").inner_text() or "")[:350]})
   if "/verify" in page.url.lower():
    raise RuntimeError("Archive navigation redirected to CAPTCHA verification page")
   meeting=page.get_by_role("link",name=re.compile(re.escape(MEETING_TEXT),re.I)).first
   if meeting.count()==0: raise RuntimeError("Meeting link not found on official annual archive")
   meeting.click(timeout=30000)
   page.wait_for_load_state("domcontentloaded",timeout=30000)
   results.append({"step":"meeting","url":page.url,"title":page.title(),"body_start":(page.locator("body").inner_text() or "")[:350]})
   for label in ITEMS:
    rec={"item":label}
    try:
     item_link=page.get_by_role("link",name=re.compile("^"+re.escape(label)+"$",re.I)).first
     if item_link.count()==0:
      rec.update({"status":"item_link_missing","url":page.url})
      results.append(rec); continue
     item_link.click(timeout=30000)
     page.wait_for_load_state("domcontentloaded",timeout=30000)
     rec["item_page_url"]=page.url
     rec["item_page_title"]=page.title()
     if "/verify" in page.url.lower():
      rec["status"]="item_page_captcha"; results.append(rec); continue
     pdf=page.locator('a[href*="download_file_f.php"]').first
     if pdf.count()==0:
      rec["status"]="pdf_link_missing"; rec["body_start"]=(page.locator("body").inner_text() or "")[:350]
      results.append(rec)
      page.go_back(wait_until="domcontentloaded"); continue
     rec["pdf_link"]=pdf.get_attribute("href")
     try:
      with page.expect_download(timeout=30000) as dl_info:
       pdf.click(timeout=30000)
      dl=dl_info.value
      target=PDF_DIR/f"2026-02-09_{label.replace(' ','_')}.pdf"
      dl.save_as(str(target))
      data=target.read_bytes()
      doc=fitz.open(stream=data,filetype="pdf")
      rec.update({"status":"downloaded","filename":target.name,"bytes":len(data),"pages":len(doc),"text_chars":sum(len(p.get_text("text")) for p in doc)})
     except PlaywrightTimeoutError as exc:
      rec.update({"status":"download_event_timeout","error":str(exc)[:500],"page_url_after_click":page.url})
     results.append(rec)
     page.goto("https://www.lietavskalucka.sk/2026-02-09-zasadnutie/mid/191663/ma0/2026/.html",wait_until="domcontentloaded",timeout=60000)
    except Exception as exc:
     rec.update({"status":"error","error":repr(exc),"page_url":page.url})
     results.append(rec)
  except Exception as exc:
   results.append({"step":"fatal","status":"failed","error":repr(exc),"url":page.url,"title":page.title()})
  browser.close()
 summary={"method":"Playwright official annual archive -> meeting -> item -> PDF download","meeting_date":"2026-02-09","results":results,
          "downloaded_pdfs":sum(x.get("status")=="downloaded" for x in results),"complete":all(x.get("status")=="downloaded" for x in results if "item" in x)}
 (OUT/"council_archive_chain_test.json").write_text(json.dumps(summary,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
 print(json.dumps({k:v for k,v in summary.items() if k!="results"},ensure_ascii=False),flush=True)
 for r in results: print(json.dumps(r,ensure_ascii=False),flush=True)
 if summary["downloaded_pdfs"]!=3: raise SystemExit(2)

if __name__=="__main__": main()

# Trigger first official archive chain download test.
