import json,time
from datetime import datetime,timezone
from pathlib import Path
import requests

seed=json.loads(Path("data/council_2026_seed.json").read_text(encoding="utf-8"))
pages=[]
for meeting in seed.get("meetings",[]):
 for item in meeting.get("items",[]):
  url=item.get("item_page")
  if url: pages.append({"meeting_date":meeting.get("date"),"type":item.get("type"),"title":item.get("title"),"url":url})
s=requests.Session()
s.headers.update({"User-Agent":"Mozilla/5.0 (compatible; LietavskaLuckaMonitor/1.0)"})
results=[]
for p in pages:
 rec={**p,"attempts":[]}
 for url in [p["url"],p["url"].replace("https://www.","https://")]:
  try:
   r=s.get("https://web.archive.org/cdx/search/cdx",params={"url":url,"output":"json","filter":"statuscode:200","fl":"timestamp,original,statuscode,mimetype,digest","collapse":"digest"},timeout=30)
   att={"url":url,"status":r.status_code}
   try:
    rows=r.json();att["snapshots"]=[dict(zip(rows[0],row)) for row in rows[1:]] if rows else []
   except Exception:att["preview"]=r.text[:300]
  except Exception as e:att={"url":url,"error":repr(e)}
  rec["attempts"].append(att)
  if att.get("snapshots"):break
  time.sleep(2)
 rec["snapshots"]=[x for a in rec["attempts"] for x in a.get("snapshots",[])]
 rec["snapshot_count"]=len(rec["snapshots"])
 results.append(rec)
 time.sleep(2)
out={"checked_at":datetime.now(timezone.utc).isoformat(),"pages_tested":len(results),"pages_with_snapshots":sum(1 for x in results if x["snapshot_count"]),"pages":results}
Path("wayback_council_pages_probe.json").write_text(json.dumps(out,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
print(json.dumps([{"date":x["meeting_date"],"type":x["type"],"title":x["title"],"snapshot_count":x["snapshot_count"],"snapshots":x["snapshots"]} for x in results],ensure_ascii=False,indent=2))
