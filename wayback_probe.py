import json
from datetime import datetime,timezone
from pathlib import Path
import requests

URLS=[
 "https://www.lietavskalucka.sk/download_file_f.php?id=2024135",
 "https://www.lietavskalucka.sk/download_file_f.php?id=1763889",
 "https://www.lietavskalucka.sk/download_file_f.php?id=1903166",
 "https://www.lietavskalucka.sk/download_file_f.php?id=1712341",
 "https://www.lietavskalucka.sk/download_file_f.php?id=2359093",
 "https://www.lietavskalucka.sk/download_file_f.php?id=2388985",
 "https://www.lietavskalucka.sk/download_file_f.php?id=2395320",
 "https://www.lietavskalucka.sk/download_file_f.php?id=2462070",
 "https://www.lietavskalucka.sk/download_file_f.php?id=2479047",
 "https://www.lietavskalucka.sk/oznamy-0.html",
 "https://www.lietavskalucka.sk/zasadnutie/mid/191663/ma0/2026/.html",
]
s=requests.Session()
s.headers.update({"User-Agent":"Mozilla/5.0 (compatible; LietavskaLuckaMonitor/1.0)"})
results=[]
for original in URLS:
 item={"original":original}
 try:
  r=s.get("https://web.archive.org/cdx/search/cdx",params={"url":original,"output":"json","filter":"statuscode:200","fl":"timestamp,original,statuscode,mimetype,digest","collapse":"digest"},timeout=45)
  item["cdx_status"]=r.status_code
  item["cdx_bytes"]=len(r.content)
  try:
   rows=r.json()
   item["snapshots"]=[dict(zip(rows[0],row)) for row in rows[1:]] if rows else []
   item["snapshot_count"]=len(item["snapshots"])
  except Exception:
   item["cdx_preview"]=r.text[:1000]
 except Exception as e:item["error"]=repr(e)
 results.append(item)
out={"checked_at":datetime.now(timezone.utc).isoformat(),"results":results}
Path("wayback_probe.json").write_text(json.dumps(out,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
print(json.dumps([{"original":x["original"],"status":x.get("cdx_status"),"snapshot_count":x.get("snapshot_count"),"snapshots":x.get("snapshots",[])[:3],"error":x.get("error")} for x in results],ensure_ascii=False,indent=2))
