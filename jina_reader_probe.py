import json
from datetime import datetime,timezone
from pathlib import Path
import requests

TARGETS=[
 "http://www.lietavskalucka.sk/oznamy-0.html",
 "https://www.lietavskalucka.sk/oznamy-0.html",
 "https://www.lietavskalucka.sk/uradna-tabula-0.html",
 "https://www.lietavskalucka.sk/zasadnutie.html",
 "https://www.lietavskalucka.sk/download_file_f.php?id=2399172",
 "https://www.lietavskalucka.sk/get_rss.php?id=4_atom",
]
s=requests.Session()
s.headers.update({"User-Agent":"Mozilla/5.0 (compatible; LietavskaLuckaMonitor/1.0)","Accept":"text/plain"})
results=[]
for target in TARGETS:
 url="https://r.jina.ai/"+target
 item={"target":target,"proxy_url":url}
 try:
  r=s.get(url,timeout=60)
  text=r.text
  item.update({"status":r.status_code,"final_url":r.url,"content_type":r.headers.get("Content-Type",""),"chars":len(text),"is_hcaptcha":any(x in text.lower() for x in ["hcaptcha","security verification","verify?redirect="]),"preview":text[:1500]})
 except Exception as e:item["error"]=repr(e)
 results.append(item)
out={"checked_at":datetime.now(timezone.utc).isoformat(),"results":results}
Path("jina_reader_probe.json").write_text(json.dumps(out,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
print(json.dumps([{"target":x["target"],"status":x.get("status"),"chars":x.get("chars"),"is_hcaptcha":x.get("is_hcaptcha"),"preview":x.get("preview","")[:300],"error":x.get("error")} for x in results],ensure_ascii=False,indent=2))
