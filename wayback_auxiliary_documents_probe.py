import json,time
from datetime import datetime,timezone
from pathlib import Path
import requests

src=json.loads(Path("data/official_auxiliary_documents_inventory_2026-12-17.json").read_text(encoding="utf-8"))
docs=[];seen=set()
for x in src["documents"]:
 if x["file_id"] in seen: continue
 seen.add(x["file_id"])
 docs.append(x)
s=requests.Session()
s.headers.update({"User-Agent":"Mozilla/5.0 (compatible; LietavskaLuckaMonitor/1.0; archival availability audit)"})
results=[]
for n,d in enumerate(docs,1):
 url=d["url"]
 rec={"file_id":d["file_id"],"title":d.get("title_attribute") or d.get("link_text"),"source_title":d.get("source_title"),"original_url":url,"attempts":[]}
 variants=[url,url.replace("https://www.","https://")]
 snapshots=[]
 for v in dict.fromkeys(variants):
  attempt={"url":v}
  for retry in range(3):
   try:
    r=s.get("https://web.archive.org/cdx/search/cdx",params={"url":v,"output":"json","filter":"statuscode:200","fl":"timestamp,original,statuscode,mimetype,digest","collapse":"digest"},timeout=35)
    attempt["status"]=r.status_code
    if r.status_code==429:
     time.sleep(5*(retry+1));continue
    rows=r.json()
    snaps=[dict(zip(rows[0],row)) for row in rows[1:]] if rows else []
    attempt["snapshots"]=snaps
    snapshots.extend(snaps)
    break
   except Exception as e:
    attempt["error"]=repr(e)
    time.sleep(2)
  rec["attempts"].append(attempt)
  if snapshots:break
 rec["snapshots"]=snapshots
 rec["snapshot_count"]=len(snapshots)
 results.append(rec)
 if n%25==0:
  print(f"Checked {n}/{len(docs)}; found snapshots in {sum(1 for x in results if x['snapshot_count'])} files")
 time.sleep(0.15)
out={"checked_at":datetime.now(timezone.utc).isoformat(),"documents_tested":len(results),"documents_with_snapshots":sum(1 for x in results if x["snapshot_count"]),"documents_without_snapshots":sum(1 for x in results if not x["snapshot_count"]),"documents":results}
Path("wayback_auxiliary_documents_probe.json").write_text(json.dumps(out,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
print(json.dumps({"documents_tested":out["documents_tested"],"documents_with_snapshots":out["documents_with_snapshots"],"documents_without_snapshots":out["documents_without_snapshots"],"examples":[{"file_id":x["file_id"],"title":x["title"],"snapshots":x["snapshots"][:2]} for x in results if x["snapshot_count"]][:20]},ensure_ascii=False,indent=2))

# Trigger one-time Wayback availability audit after workflow registration.
