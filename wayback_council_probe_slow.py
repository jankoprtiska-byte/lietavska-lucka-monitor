import json,time
from datetime import datetime,timezone
from pathlib import Path
import requests

seed=json.loads(Path("data/council_2026_seed.json").read_text(encoding="utf-8"))
docs=[]
for m in seed.get("meetings",[]):
 for i in m.get("items",[]):
  if i.get("url") and "download_file_f.php" in i["url"] and not i.get("archive_verified") and not i.get("web_reader_verified"):
   docs.append({"meeting_date":m.get("date"),"type":i.get("type"),"title":i.get("title"),"url":i["url"]})
s=requests.Session()
s.headers.update({"User-Agent":"Mozilla/5.0 (compatible; LietavskaLuckaMonitor/1.0)"})
results=[]
for n,doc in enumerate(docs):
 item={**doc,"attempts":[]}
 variants=[doc["url"],doc["url"].replace("https://www.","https://")]
 for url in dict.fromkeys(variants):
  attempt={"url":url}
  for retry in range(2):
   try:
    r=s.get("https://web.archive.org/cdx/search/cdx",params={"url":url,"output":"json","filter":"statuscode:200","fl":"timestamp,original,statuscode,mimetype,digest","collapse":"digest"},timeout=30)
    attempt["status"]=r.status_code
    if r.status_code==429:
     time.sleep(8)
     continue
    rows=r.json()
    snaps=[dict(zip(rows[0],row)) for row in rows[1:]] if rows else []
    attempt["snapshots"]=snaps
    break
   except Exception as e:attempt["error"]=repr(e)
  item["attempts"].append(attempt)
  if attempt.get("snapshots"):break
  time.sleep(2)
 item["snapshots"]=[snap for a in item["attempts"] for snap in a.get("snapshots",[])]
 item["snapshot_count"]=len(item["snapshots"])
 results.append(item)
 time.sleep(2)
out={"checked_at":datetime.now(timezone.utc).isoformat(),"documents_tested":len(results),"documents_with_snapshots":sum(1 for x in results if x["snapshot_count"]),"documents":results}
Path("wayback_council_probe_slow.json").write_text(json.dumps(out,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
print(json.dumps([{"date":x["meeting_date"],"type":x["type"],"title":x["title"],"snapshot_count":x["snapshot_count"],"snapshots":x["snapshots"][:2],"attempts":x["attempts"]} for x in results],ensure_ascii=False,indent=2))
