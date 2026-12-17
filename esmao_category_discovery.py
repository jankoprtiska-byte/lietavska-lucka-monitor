import json,re
from datetime import datetime,timezone
from pathlib import Path
import requests
from bs4 import BeautifulSoup
import xml.etree.ElementTree as ET

BASE="https://lietavskalucka.esmao.sk"
URLS=[BASE+"/",BASE+"/robots.txt",BASE+"/sitemap.xml",BASE+"/cms/novinky",BASE+"/cms/novinky/zoznam?CompanyOwnerID=1323",BASE+"/cms/novinky/zoznam?CompanyOwnerID=1323&page=2",BASE+"/cms/novinky/zoznam?CompanyOwnerID=1323&page=3",BASE+"/cms/novinky/zoznam?CompanyOwnerID=1323&page=4",BASE+"/edem/uradna-tabula/zoznam",BASE+"/rss/news/1323?slug=obec-lietavska-lucka",BASE+"/rss/noticeboard/1323?slug=obec-lietavska-lucka",BASE+"/session/zoznam",BASE+"/County"]
s=requests.Session()
s.headers.update({"User-Agent":"Mozilla/5.0 (compatible; LietavskaLuckaMonitor/1.0)"})
results=[]
for url in URLS:
 item={"url":url}
 try:
  r=s.get(url,timeout=45)
  item.update({"status":r.status_code,"final_url":r.url,"content_type":r.headers.get("Content-Type",""),"bytes":len(r.content)})
  if url.endswith("sitemap.xml"):
   try:
    root=ET.fromstring(r.content)
    locs=[x.text for x in root.findall(".//{*}loc") if x.text]
    item["urls"]=locs
    item["url_count"]=len(locs)
   except Exception as e:item["parse_error"]=repr(e);item["preview"]=r.text[:1000]
  elif url.endswith("robots.txt"):
   item["text"]=r.text[:5000]
  else:
   item["looks_xml"]=r.content.lstrip().startswith(b"<?xml") or b"<feed" in r.content[:1000].lower() or b"<rss" in r.content[:1000].lower()
   item["hcaptcha"]="hcaptcha" in r.text.lower() or "verify?redirect" in r.url.lower()
   soup=BeautifulSoup(r.text,"html.parser")
   item["title"]=soup.title.get_text(" ",strip=True) if soup.title else None
   links=[]
   for a in soup.find_all("a",href=True):
    href=a["href"]
    if href.startswith("/"):href=BASE+href
    if href.startswith("http") and "esmao.sk" in href:
     links.append({"text":a.get_text(" ",strip=True)[:180],"url":href})
   item["links"]=links
   item["keyword_links"]=[x for x in links if re.search(r"objedn|faktur|zmluv|order|invoice|contract|rozpočet|úradná tabuľa|novink|session|zasad",x["text"]+" "+x["url"],re.I)]
 except Exception as e:item["error"]=repr(e)
 results.append(item)
out={"checked_at":datetime.now(timezone.utc).isoformat(),"results":results}
Path("esmao_category_discovery.json").write_text(json.dumps(out,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
print(json.dumps([{"url":x["url"],"status":x.get("status"),"title":x.get("title"),"url_count":x.get("url_count"),"links":len(x.get("links",[])),"keyword_links":x.get("keyword_links",[]),"error":x.get("error")} for x in results],ensure_ascii=False,indent=2))
