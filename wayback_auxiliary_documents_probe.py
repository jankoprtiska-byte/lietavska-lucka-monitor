import json,time
from datetime import datetime,timezone
from pathlib import Path
import requests

src=json.loads(Path("data/official_auxiliary_documents_inventory_2026-12-17.json").read_text(encoding="utf-8"))
docs=[];seen=set()
for x in src["documents"]:
 if x["file_id"] in seen:continue
 seen.add(x["file_id"]);docs.append(x)
s=requests.Session()
s.headers.update({"User-Agent":"Mozilla/5.0 (compatible; LietavskaLuckaMonitor/1.0; archival availability audit)"})
results=[]
for n,d in enumerate(docs,1):
 original=d["url"]
 rec={"file_id":d["file_id"],"title":d.get("title_attribute") or d.get("link_text"),"source_title":d.get("source_title"),"original_url":original,"attempts":[]}
 variants=[original,original.replace("https://www.","https://"),original.replace("https://","http://")]
 snapshot=None
 for v in dict.fromkeys(variants):
  attempt={"url":v}
  try:
   r=s.get("https://archive.org/wayback/available",params={"url":v},timeout=45)
   attempt["status"]=r.status_code
   if r.status_code==200:
    j=r.json()
    closest=j.get("archived_snapshots",{}).get("closest",{})
    attempt["snapshot_found"]=bool(closest.get("url"))
    if closest.get("url"):
     snapshot={"url":closest["url"],"timestamp":closest.get("timestamp"),"status":closest.get("status"),"original":v}
     attempt["selected"]=True
     rec["snapshot"]=snapshot
     break
   else:attempt["preview"]=r.text[:200]
  except Exception as e:attempt["error"]=repr(e)
  rec["attempts"].append(attempt)
  if snapshot:break
 rec["snapshot_found"]=bool(snapshot)
 results.append(rec)
 if n%25==0:
  print(f"Checked {n}/{len(docs)}; snapshots found: {sum(1 for x in results if x['snapshot_found'])}")
 time.sleep(0.20)
# Test raw binary replay for up to the first 10 documents with a snapshot.
tested=0
for rec in results:
 if not rec.get("snapshot_found") or tested>=10:continue
 snap=rec["snapshot"]
 raw_url=f"https://web.archive.org/web/{snap['timestamp']}id_/{snap['original']}"
 try:
  r=s.get(raw_url,timeout=60,allow_redirects=True)
  rec["raw_replay_test"]={"url":raw_url,"status":r.status_code,"final_url":r.url,"content_type":r.headers.get("Content-Type",""),"bytes":len(r.content),"pdf_signature":r.content.startswith(b"%PDF-"),"html_challenge":b"captcha" in r.content[:20000].lower()}
 except Exception as e:rec["raw_replay_test"]={"error":repr(e)}
 tested+=1
 time.sleep(0.3)
out={"checked_at":datetime.now(timezone.utc).isoformat(),"api":"https://archive.org/wayback/available","documents_tested":len(results),"documents_with_snapshots":sum(1 for x in results if x["snapshot_found"]),"documents_without_snapshots":sum(1 for x in results if not x["snapshot_found"]),"raw_replay_tested":tested,"raw_replay_pdf_count":sum(1 for x in results if x.get("raw_replay_test",{}).get("pdf_signature")),"documents":results}
Path("wayback_auxiliary_documents_probe.json").write_text(json.dumps(out,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
print(json.dumps({"documents_tested":out["documents_tested"],"documents_with_snapshots":out["documents_with_snapshots"],"documents_without_snapshots":out["documents_without_snapshots"],"raw_replay_tested":tested,"raw_replay_pdf_count":out["raw_replay_pdf_count"],"raw_tests":[{"id":x["file_id"],"title":x["title"],"test":x.get("raw_replay_test")} for x in results if x.get("raw_replay_test")]},ensure_ascii=False,indent=2))
