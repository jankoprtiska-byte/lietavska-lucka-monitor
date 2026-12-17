import json
from datetime import datetime, timezone
from pathlib import Path
import requests
import xml.etree.ElementTree as ET
from urllib.parse import quote_plus

QUERIES = [
    "site:lietavskalucka.sk/oznamy-0.html",
    "site:lietavskalucka.sk/uradna-tabula-0.html",
    "site:lietavskalucka.sk/zasadnutie",
    "site:lietavskalucka.sk/dokumenty-obce.html",
    'site:lietavskalucka.sk "Lietavská Lúčka" 2026',
    'site:lietavskalucka.sk "cementáreň Lietavská Lúčka"',
]
s=requests.Session()
s.headers.update({"User-Agent":"Mozilla/5.0 (compatible; LietavskaLuckaMonitor/1.0)"})
results=[]
for q in QUERIES:
    url="https://www.bing.com/search?format=rss&q="+quote_plus(q)
    item={"query":q,"url":url}
    try:
        r=s.get(url,timeout=35)
        item["status_code"]=r.status_code
        item["content_type"]=r.headers.get("Content-Type","")
        item["bytes"]=len(r.content)
        item["looks_xml"]=r.content.lstrip().startswith(b"<?xml") or b"<rss" in r.content[:500].lower()
        item["blocked"]=any(x in r.text.lower() for x in ["captcha","unusual traffic","verify you are human"])
        if item["looks_xml"]:
            root=ET.fromstring(r.content)
            channel=root.find("channel")
            items=[]
            if channel is not None:
                for x in channel.findall("item"):
                    items.append({"title":x.findtext("title"),"link":x.findtext("link"),"pubDate":x.findtext("pubDate"),"description":x.findtext("description")})
            item["items"]=items
            item["item_count"]=len(items)
        else:
            item["preview"]=r.text[:500]
    except Exception as e:
        item["error"]=repr(e)
    results.append(item)
out={"checked_at":datetime.now(timezone.utc).isoformat(),"results":results}
Path("bing_rss_probe.json").write_text(json.dumps(out,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
print(json.dumps(out,ensure_ascii=False,indent=2))
