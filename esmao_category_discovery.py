import json,re
from datetime import datetime,timezone
from pathlib import Path
import requests
from bs4 import BeautifulSoup
import xml.etree.ElementTree as ET

BASE="https://lietavskalucka.esmao.sk"
URLS=[BASE+"/cms/novinky/zoznam?CompanyOwnerID=1323",BASE+"/cms/novinky/zoznam?CompanyOwnerID=1323&page=2",BASE+"/cms/novinky/zoznam?CompanyOwnerID=1323&Page=2",BASE+"/cms/novinky/zoznam?CompanyOwnerID=1323&PageIndex=2",BASE+"/cms/novinky/zoznam?CompanyOwnerID=1323&strana=2",BASE+"/cms/novinky/zoznam?CompanyOwnerID=1323&offset=9",BASE+"/cms/novinky/zoznam?CompanyOwnerID=1323&start=9",BASE+"/cms/novinky/zoznam?CompanyOwnerID=1323&skip=9",BASE+"/cms/novinky/zoznam?CompanyOwnerID=1323&limit=100",BASE+"/cms/novinky/zoznam?CompanyOwnerID=1323&perPage=100",BASE+"/cms/novinky/zoznam?CompanyOwnerID=1323&pageSize=100",BASE+"/cms/novinky/zoznam?CompanyOwnerID=1323&take=100",BASE+"/cms/novinky/zoznam?CompanyOwnerID=1323&count=100",BASE+"/rss/news/1323?slug=obec-lietavska-lucka",BASE+"/rss/news/1323?slug=obec-lietavska-lucka&limit=100",BASE+"/rss/news/1323?slug=obec-lietavska-lucka&count=100",BASE+"/rss/news/1323?slug=obec-lietavska-lucka&page=2",BASE+"/",BASE+"/robots.txt",BASE+"/sitemap.xml",BASE+"/cms/novinky",BASE+"/edem/uradna-tabula/zoznam",BASE+"/rss/noticeboard/1323?slug=obec-lietavska-lucka",BASE+"/session/zoznam",BASE+"/County",BASE+"/cms/novinky/zoznam?CompanyOwnerID=1323&FromDate=2026-01-01&ToDate=2026-12-31",BASE+"/cms/novinky/zoznam?CompanyOwnerID=1323&FromDate=01.01.2026&ToDate=31.12.2026",BASE+"/cms/novinky/zoznam?FromDate=2026-01-01&ToDate=2026-12-31",BASE+"/cms/novinky/zoznam?CompanyOwnerID=1323&FromDate=2026-09-01&ToDate=2026-12-31",BASE+"/cms/novinky/zoznam?CompanyOwnerID=1323&FromDate=2026-01-01&ToDate=2026-06-30",BASE+"/cms/novinky/zoznam?CompanyOwnerID=1323&SearchText=trhacie",BASE+"/cms/novinky/zoznam?CompanyOwnerID=1323&SearchText=cement",BASE+"/cms/novinky/zoznam?CompanyOwnerID=1323&SearchText=odpad"]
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
   if item["looks_xml"]:
    try:
     root=ET.fromstring(r.content)
     item["rss_items"]=[{"title":x.findtext("title"),"link":x.findtext("link"),"pubDate":x.findtext("pubDate"),"description":(x.findtext("description") or "")[:500]} for x in root.findall(".//item")]
    except Exception as e:item["xml_parse_error"]=repr(e)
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
   item["news_items"]=[x for x in links if "/cms/news/" in x["url"]]
   item["forms"]=[{"action":f.get("action"),"method":f.get("method"),"inputs":[{"name":i.get("name"),"type":i.get("type"),"value":i.get("value"),"options":[{"value":o.get("value"),"text":o.get_text(" ",strip=True)} for o in i.find_all("option")]} for i in f.find_all(["input","select","button"])]} for f in soup.find_all("form")]
   item["pager_text"]=[a.get_text(" ",strip=True) for a in soup.find_all(["a","button"]) if re.search(r"ďal|next|prev|strana|page|\\b[1-9]\\b",a.get_text(" ",strip=True),re.I)]
   item["html_pagination_hints"]=re.findall(r"(?i).{0,80}(?:pagination|pager|page=|offset|limit).{0,120}",r.text)[:30]
   item["keyword_links"]=[x for x in links if re.search(r"objedn|faktur|zmluv|order|invoice|contract|rozpočet|úradná tabuľa|novink|session|zasad",x["text"]+" "+x["url"],re.I)]
 except Exception as e:item["error"]=repr(e)
 results.append(item)
out={"checked_at":datetime.now(timezone.utc).isoformat(),"results":results}
Path("esmao_category_discovery.json").write_text(json.dumps(out,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
print(json.dumps([{"url":x["url"],"status":x.get("status"),"title":x.get("title"),"url_count":x.get("url_count"),"links":len(x.get("links",[])),"news_items":x.get("news_items",[]),"rss_items":x.get("rss_items",[]),"forms":x.get("forms",[]),"pager_text":x.get("pager_text",[]),"pagination_hints":x.get("html_pagination_hints",[]),"error":x.get("error")} for x in results],ensure_ascii=False,indent=2))
