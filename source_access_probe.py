#!/usr/bin/env python3
"""Check public feeds, sitemaps, robots and likely data endpoints for municipality sources."""
import json,re
from datetime import datetime,timezone
from urllib.parse import urljoin
from html.parser import HTMLParser
import requests

HEADERS={"User-Agent":"Mozilla/5.0 (compatible; LietavskaLuckaMonitor/1.0)"}
TARGETS={
 "official":"https://www.lietavskalucka.sk",
 "esmao":"https://lietavskalucka.esmao.sk",
 "cuet":"https://cuet.slovensko.sk"
}
PATHS=[
 "/robots.txt","/sitemap.xml","/sitemap_index.xml","/sitemap-index.xml","/sitemap.php",
 "/rss","/rss/","/rss.xml","/feed","/feed/","/feed.xml","/atom.xml",
 "/api","/api/","/swagger","/swagger/index.html","/swagger/v1/swagger.json","/openapi.json"
]
class P(HTMLParser):
 def __init__(self): super().__init__(); self.alts=[]; self.scripts=[]; self.links=[]
 def handle_starttag(self,tag,attrs):
  a=dict(attrs)
  if tag=="link" and a.get("rel","").lower()=="alternate": self.alts.append(a)
  if tag=="script" and a.get("src"): self.scripts.append(a["src"])
  if tag=="a" and a.get("href"): self.links.append({"text":"","href":a["href"]})
 def handle_data(self,d):
  if self.links and not self.links[-1]["text"]: self.links[-1]["text"]=d.strip()
def main():
 s=requests.Session(); results=[]
 for name,base in TARGETS.items():
  for path in PATHS:
   url=base+path
   try:
    r=s.get(url,headers=HEADERS,timeout=(12,35),allow_redirects=True)
    ct=r.headers.get("Content-Type","")
    item={"source":name,"url":url,"status":r.status_code,"final_url":r.url,"content_type":ct,"bytes":len(r.content),"server":r.headers.get("Server"),"last_modified":r.headers.get("Last-Modified")}
    if "xml" in ct.lower() or path.endswith(".xml") or path=="/robots.txt":
     item["body_prefix"]=r.text[:1200]
     item["sitemap_locs"]=re.findall(r"<loc>(.*?)</loc>",r.text,re.I)[:100]
    if "html" in ct.lower():
     p=P(); p.feed(r.text); item["alternate_feeds"]=p.alts; item["script_urls"]=[urljoin(base,x) for x in p.scripts]; item["interesting_links"]=[x for x in p.links if re.search(r"rss|feed|sitemap|api|novink|tabul|zasad",x["href"]+" "+x["text"],re.I)][:40]
    results.append(item)
   except Exception as e: results.append({"source":name,"url":url,"error":repr(e)})
 # Inspect official source page headers/alternate links and relevant listing pages.
 pages=[
  ("official","https://www.lietavskalucka.sk/"),
  ("official","https://www.lietavskalucka.sk/oznamy-0.html"),
  ("official","https://www.lietavskalucka.sk/uradna-tabula-0.html"),
  ("official","https://www.lietavskalucka.sk/zasadnutie.html"),
  ("esmao","https://lietavskalucka.esmao.sk/cms/novinky/zoznam?CompanyOwnerID=1323"),
  ("esmao","https://lietavskalucka.esmao.sk/edem/uradna-tabula/zoznam"),
  ("esmao","https://lietavskalucka.esmao.sk/session/zoznam"),
 ]
 for name,url in pages:
  try:
   r=s.get(url,headers=HEADERS,timeout=(12,45),allow_redirects=True)
   p=P(); p.feed(r.text)
   results.append({"source":name,"page":url,"status":r.status_code,"final_url":r.url,"content_type":r.headers.get("Content-Type",""),"bytes":len(r.content),"alternate_feeds":p.alts,"scripts":[urljoin(TARGETS[name],x) for x in p.scripts],"links":[x for x in p.links if re.search(r"rss|feed|sitemap|api|page=|novink|tabul|zasad|session",x["href"]+" "+x["text"],re.I)][:80]})
  except Exception as e: results.append({"source":name,"page":url,"error":repr(e)})
 report={"checked_at_utc":datetime.now(timezone.utc).isoformat(),"results":results}
 import os; os.makedirs("diagnostics",exist_ok=True)
 with open("diagnostics/source_access_probe.json","w",encoding="utf-8") as f: json.dump(report,f,ensure_ascii=False,indent=2)
 print(json.dumps(results,ensure_ascii=False,indent=2))
if __name__=="__main__": main()
