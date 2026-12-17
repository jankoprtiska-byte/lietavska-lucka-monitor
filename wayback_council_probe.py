import json
from datetime import datetime,timezone
from pathlib import Path
import requests

seed=json.loads(Path("data/council_2026_seed.json").read_text(encoding="utf-8"))
docs=[]
for meeting in seed.get("meetings",[]):
 for item in meeting.get("items",[]):
  url=item.get("url")
  if url and "download_file_f.php" in url:
   docs.append({"meeting_date":meeting.get("date"),"type":item.get("type"),"title":item.get("title"),"url":url})
s=requests.Session()
s.headers.update({"User-Agent":"Mozilla/5.0 (compatible; LietavskaLuckaMonitor/1.0)"})
results=[]
for doc in docs:
 variants=[doc["url"],doc["url"].replace("https://www.","https://"),doc["url"].replace("https://","http://"),doc["url"].replace("https://www.","http://")]
 snapshots=[]
 for url in dict.fromkeys(variants):
  rec={"url":url}
  try:
   r=s.get("https://web.archive.org/cdx/search/cdx",params={"url":url,"output":"json","filter":"statuscode:200","fl":"timestamp,original,statuscode,mimetype,digest","collapse":"digest"},timeout=45)
   rec["status"]=r.status_code
   try:
    rows=r.json()
    snaps=[dict(zip(rows[0],row)) for row in rows[1:]] if rows else []
    rec["snapshots"]=snaps
    snapshots.extend(snaps)
   except Exception:rec["preview"]=r.text[:300]
  except Exception as e:rec["error"]=repr(e)
  doc.setdefault("variant_checks",[]).append(rec)
 doc["snapshots"]=snapshots
 doc["snapshot_count"]=len(snapshots)
 results.append(doc)
out={"checked_at":datetime.now(timezone.utc).isoformat(),"documents_tested":len(results),"documents_with_snapshots":sum(1 for x in results if x["snapshot_count"]),"documents":results}
Path("wayback_council_probe.json").write_text(json.dumps(out,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
print(json.dumps([{"date":x["meeting_date"],"type":x["type"],"title":x["title"],"snapshot_count":x["snapshot_count"],"snapshots":x["snapshots"][:2]} for x in results],ensure_ascii=False,indent=2))
