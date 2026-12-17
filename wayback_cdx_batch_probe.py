import json,time
from datetime import datetime,timezone
from pathlib import Path
import requests

src=json.loads(Path("data/official_auxiliary_documents_inventory_2026-12-17.json").read_text(encoding="utf-8"))
docs=[];seen=set()
for x in src["documents"]:
 if x["file_id"] in seen:continue
 seen.add(x["file_id"]);docs.append(x)
docs=docs[:10]
s=requests.Session()
s.headers.update({"User-Agent":"Mozilla/5.0 (compatible; LietavskaLuckaMonitor/1.0)"})
results=[]
for d in docs:
 url=d["url"]
 try:
  r=s.get("https://archive.org/wayback/available",params={"url":url},timeout=60)
  rec={"file_id":d["file_id"],"title":d.get("title_attribute") or d.get("link_text"),"status":r.status_code,"request_url":r.url}
  try:
   j=r.json();rec["archived_snapshots"]=j.get("archived_snapshots",{})
   closest=rec["archived_snapshots"].get("closest",{})
   rec["snapshot_found"]=bool(closest.get("url"))
   rec["snapshot_url"]=closest.get("url")
   rec["timestamp"]=closest.get("timestamp")
   rec["available_status"]=closest.get("status")
  except Exception as e:rec["parse_error"]=repr(e);rec["preview"]=r.text[:300]
 except Exception as e:rec={"file_id":d["file_id"],"error":repr(e)}
 results.append(rec);time.sleep(0.25)
out={"checked_at":datetime.now(timezone.utc).isoformat(),"api":"https://archive.org/wayback/available","tested":len(results),"snapshots_found":sum(1 for x in results if x.get("snapshot_found")),"results":results}
Path("wayback_cdx_batch_probe.json").write_text(json.dumps(out,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
print(json.dumps(out,ensure_ascii=False,indent=2))
