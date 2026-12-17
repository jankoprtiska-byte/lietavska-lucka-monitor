import json
from datetime import datetime,timezone
from pathlib import Path
import requests

IDS=["2024135","1962882","1817571","1160502","2462070","2479047"]
URLS=["https://www.lietavskalucka.sk/dokumenty-obce.html"]
for id in IDS:
 for host in ["www.lietavskalucka.sk","lietavskalucka.sk"]:
  for scheme in ["https","http"]:
   URLS.append(f"{scheme}://{host}/download_file_f.php?id={id}")
s=requests.Session()
s.headers.update({"User-Agent":"Mozilla/5.0 (compatible; LietavskaLuckaMonitor/1.0)"})
results=[]
for original in URLS:
 item={"original":original}
 try:
  r=s.get("https://web.archive.org/cdx/search/cdx",params={"url":original,"output":"json","filter":"statuscode:200","fl":"timestamp,original,statuscode,mimetype,digest","collapse":"digest"},timeout=45)
  item["status"]=r.status_code
  try:
   rows=r.json()
   item["snapshots"]=[dict(zip(rows[0],row)) for row in rows[1:]] if rows else []
   item["snapshot_count"]=len(item["snapshots"])
  except Exception:item["preview"]=r.text[:500]
 except Exception as e:item["error"]=repr(e)
 results.append(item)
out={"checked_at":datetime.now(timezone.utc).isoformat(),"results":results}
Path("wayback_probe_variants.json").write_text(json.dumps(out,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
print(json.dumps([{"url":x["original"],"status":x.get("status"),"count":x.get("snapshot_count"),"snapshots":x.get("snapshots",[])[:2],"error":x.get("error")} for x in results],ensure_ascii=False,indent=2))
