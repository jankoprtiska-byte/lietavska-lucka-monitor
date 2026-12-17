import json,time
from datetime import datetime,timezone
from pathlib import Path
import requests,fitz

seed_path=Path("data/council_2026_seed.json")
seed=json.loads(seed_path.read_text(encoding="utf-8"))
docs=[]
for meeting in seed.get("meetings",[]):
 for item in meeting.get("items",[]):
  if item.get("url"):
   docs.append({"meeting_date":meeting["date"],"type":item.get("type"),"title":item.get("title"),"filename":item.get("filename"),"original_url":item["url"],"already_verified":bool(item.get("web_reader_verified") or item.get("archive_verified") or item.get("wayback_verified"))})
s=requests.Session()
s.headers.update({"User-Agent":"Mozilla/5.0 (compatible; LietavskaLuckaMonitor/1.0; archival availability audit)"})
results=[]
for n,d in enumerate(docs,1):
 rec=dict(d)
 try:
  r=s.get("https://archive.org/wayback/available",params={"url":d["original_url"]},timeout=60)
  rec["availability_status"]=r.status_code
  j=r.json() if r.status_code==200 else {}
  closest=j.get("archived_snapshots",{}).get("closest",{})
  rec["snapshot_found"]=bool(closest.get("url"))
  if closest.get("url"):
   rec["snapshot_url"]=closest.get("url")
   rec["timestamp"]=closest.get("timestamp")
   rec["snapshot_status"]=closest.get("status")
   raw_url=f"https://web.archive.org/web/{closest.get('timestamp')}id_/{d['original_url']}"
   try:
    b=s.get(raw_url,timeout=90,allow_redirects=True)
    rec["raw_download"]={"status":b.status_code,"final_url":b.url,"content_type":b.headers.get("Content-Type",""),"bytes":len(b.content),"pdf_signature":b.content.startswith(b"%PDF-")}
    if b.status_code==200 and b.content.startswith(b"%PDF-"):
     doc=fitz.open(stream=b.content,filetype="pdf")
     pages=[]
     for page in doc:
      pages.append(page.get_text("text"))
     rec["pdf_pages"]=len(pages)
     rec["text_chars"]=sum(len(x) for x in pages)
     rec["text_pages"]=sum(1 for x in pages if x.strip())
     rec["text_preview"]="\n".join(x for x in pages if x.strip())[:2500]
     rec["text_extraction_status"]="extracted" if rec["text_chars"]>0 else "downloaded_no_text_needs_ocr"
     rec["pdf_base64_saved"]=False
   except Exception as e:rec["raw_download_error"]=repr(e)
 except Exception as e:rec["availability_error"]=repr(e)
 results.append(rec)
 if n%5==0:print(f"Checked {n}/{len(docs)}; snapshots {sum(1 for x in results if x.get('snapshot_found'))}; PDF binaries {sum(1 for x in results if x.get('raw_download',{}).get('pdf_signature'))}",flush=True)
 time.sleep(0.25)
out={"checked_at":datetime.now(timezone.utc).isoformat(),"api":"https://archive.org/wayback/available","documents_tested":len(results),"snapshots_found":sum(1 for x in results if x.get("snapshot_found")),"pdf_binaries_retrieved":sum(1 for x in results if x.get("raw_download",{}).get("pdf_signature")),"text_extracted":sum(1 for x in results if x.get("text_extraction_status")=="extracted"),"results":results}
Path("data/council_2026_wayback_availability_2026-12-17.json").write_text(json.dumps(out,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
# Update only fields supported by this run; preserve the original source URLs and prior verified information.
byurl={x["original_url"]:x for x in results}
for meeting in seed.get("meetings",[]):
 for item in meeting.get("items",[]):
  x=byurl.get(item.get("url"))
  if not x:continue
  item["wayback_availability_checked"]=True
  item["wayback_availability_status"]=x.get("availability_status")
  item["wayback_snapshot_found"]=bool(x.get("snapshot_found"))
  if x.get("snapshot_found"):
   item["wayback_snapshot_url"]=x.get("snapshot_url")
   item["wayback_snapshot_timestamp"]=x.get("timestamp")
  if x.get("raw_download",{}).get("pdf_signature"):
   item["wayback_pdf_binary_verified"]=True
   item["wayback_pdf_pages"]=x.get("pdf_pages")
   item["wayback_text_chars"]=x.get("text_chars")
   item["wayback_text_pages"]=x.get("text_pages")
   item["wayback_text_extraction_status"]=x.get("text_extraction_status")
   if x.get("text_extraction_status")=="extracted":
    item["wayback_verified"]=True
    item["archive_verified"]=True
    item["status"]="wayback_pdf_text_parsed"
    item["archive_source"]="Internet Archive Wayback Machine"
    item["archive_timestamp"]=x.get("timestamp")
    item["archive_pdf_pages"]=x.get("pdf_pages")
    item["archive_text_extraction_status"]="pdf_text_extracted_from_wayback_snapshot"
seed["wayback_availability_audit"]={"checked_at_utc":datetime.now(timezone.utc).isoformat(),"documents_tested":len(results),"snapshots_found":out["snapshots_found"],"pdf_binaries_retrieved":out["pdf_binaries_retrieved"],"text_extracted":out["text_extracted"],"report_file":"data/council_2026_wayback_availability_2026-12-17.json"}
seed["wayback_verified_documents"]=sum(1 for m in seed["meetings"] for i in m["items"] if i.get("wayback_verified") or i.get("archive_verified"))
seed["wayback_verified_pages"]=sum(i.get("archive_pdf_pages",0) or 0 for m in seed["meetings"] for i in m["items"] if i.get("wayback_verified") or i.get("archive_verified"))
seed["verified_document_links"]=sum(1 for m in seed["meetings"] for i in m["items"] if i.get("web_reader_verified") or i.get("wayback_verified") or i.get("archive_verified"))
seed["unverified_document_links"]=25-seed["verified_document_links"]
seed["pdf_links_directly_verified"]=seed["verified_document_links"]
seed["pdf_text_extracted"]=seed["verified_document_links"]
seed["web_text_extraction_complete"]=seed["verified_document_links"]==25
seed["correction_note"]="Current audit distinguishes directly web-indexed PDF text and Wayback archived PDF text. Documents are only counted verified when a PDF binary was retrieved and its text extracted; search-result snippets or secondary references alone do not count."
seed_path.write_text(json.dumps(seed,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
print(json.dumps({k:out[k] for k in ["documents_tested","snapshots_found","pdf_binaries_retrieved","text_extracted"]},ensure_ascii=False))

# Trigger one-time council Wayback audit after workflow registration.
