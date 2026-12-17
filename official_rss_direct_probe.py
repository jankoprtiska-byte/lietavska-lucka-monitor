import json
from datetime import datetime, timezone
from pathlib import Path
import requests
import xml.etree.ElementTree as ET

s=requests.Session()
s.headers.update({"User-Agent":"Mozilla/5.0 (compatible; LietavskaLuckaMonitor/1.0)"})
results=[]
for i in range(1,31):
    feed_id=f"{i}_atom"
    url=f"https://www.lietavskalucka.sk/get_rss.php?id={feed_id}"
    item={"id":feed_id,"requested_url":url}
    try:
        r=s.get(url,timeout=25,allow_redirects=True)
        data=r.content
        item.update({"status_code":r.status_code,"final_url":r.url,"content_type":r.headers.get("Content-Type",""),"bytes":len(data),"prefix":data[:80].decode("utf-8","replace")})
        item["looks_xml"]=data.lstrip().startswith(b"<?xml") or b"<feed" in data[:1000].lower() or b"<rss" in data[:1000].lower()
        item["verify_redirect"]="/verify?redirect=" in r.url
        if item["looks_xml"]:
            try:
                root=ET.fromstring(data)
                entries=root.findall(".//{*}entry")+root.findall(".//{*}item")
                item["entry_count"]=len(entries)
                item["entries"]=[{"title":e.findtext("{*}title"),"link":(e.find("{*}link").attrib.get("href") if e.find("{*}link") is not None else e.findtext("{*}link")),"updated":e.findtext("{*}updated") or e.findtext("{*}pubDate")} for e in entries[:20]]
            except Exception as e:item["xml_parse_error"]=repr(e)
    except Exception as e:item["error"]=repr(e)
    results.append(item)
out={"checked_at":datetime.now(timezone.utc).isoformat(),"tested":len(results),"results":results}
Path("official_rss_direct_probe.json").write_text(json.dumps(out,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
print(json.dumps({"tested":len(results),"results":[{"id":x["id"],"status":x.get("status_code"),"verify":x.get("verify_redirect"),"xml":x.get("looks_xml"),"entries":x.get("entry_count"),"error":x.get("error")} for x in results]},ensure_ascii=False,indent=2))
