import json,re
from datetime import datetime,timezone
from pathlib import Path
import requests

src=json.loads(Path("data/official_auxiliary_documents_inventory_2026-12-17.json").read_text(encoding="utf-8"))
ids=list(dict.fromkeys(x["file_id"] for x in src["documents"]))[:10]
pattern=".*download_file_f\\.php\\?id=("+"|".join(ids)+").*"
params={"url":"www.lietavskalucka.sk/download_file_f.php*","matchType":"prefix","output":"json","filter":["statuscode:200","original:"+pattern],"fl":"timestamp,original,statuscode,mimetype,digest","collapse":"urlkey"}
r=requests.get("https://web.archive.org/cdx/search/cdx",params=params,timeout=90,headers={"User-Agent":"Mozilla/5.0 (compatible; LietavskaLuckaMonitor/1.0)"})
out={"checked_at":datetime.now(timezone.utc).isoformat(),"status":r.status_code,"request_url":r.url,"bytes":len(r.content),"preview":r.text[:2000]}
try:
 rows=r.json();out["rows"]=[dict(zip(rows[0],x)) for x in rows[1:]] if rows else []
except Exception as e:out["parse_error"]=repr(e)
Path("wayback_cdx_batch_probe.json").write_text(json.dumps(out,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
print(json.dumps(out,ensure_ascii=False,indent=2))

# Trigger one-time batched CDX probe.
