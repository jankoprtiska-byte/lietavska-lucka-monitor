import json,requests,xml.etree.ElementTree as ET
from datetime import datetime,timezone
BASE="https://lietavskalucka.esmao.sk"
HEADERS={"User-Agent":"Mozilla/5.0 (compatible; LietavskaLuckaMonitor/1.0)","Accept":"application/rss+xml, application/atom+xml, application/xml, text/xml, */*"}
FEEDS={
 "noticeboard":"/rss/noticeboard/1323?slug=obec-lietavska-lucka",
 "news":"/rss/news/1323?slug=obec-lietavska-lucka",
 "activity":"/rss/activity/1323?slug=obec-lietavska-lucka",
 "noticeboard_no_slug":"/rss/noticeboard/1323",
 "noticeboard_owner_param":"/rss/noticeboard/1323?CompanyOwnerID=1323",
 "noticeboard_alt_slug":"/rss/noticeboard/1323?slug=lietavska-lucka",
 "news_no_slug":"/rss/news/1323",
 "activity_no_slug":"/rss/activity/1323",
 "session_candidate":"/rss/session/1323?slug=obec-lietavska-lucka",
 "sessions_candidate":"/rss/sessions/1323?slug=obec-lietavska-lucka",
}
def main():
 s=requests.Session(); results={}
 for name,path in FEEDS.items():
  url=BASE+path
  try:
   r=s.get(url,headers=HEADERS,timeout=(15,60),allow_redirects=True)
   item={"url":url,"status":r.status_code,"final_url":r.url,"content_type":r.headers.get("Content-Type",""),"bytes":len(r.content),"prefix":r.text[:250]}
   try:
    root=ET.fromstring(r.content); item["root"]=root.tag
    channel=root.find("./channel")
    item["channel_title"]=channel.findtext("title") if channel is not None else None
    entries=root.findall(".//item")+root.findall(".//{http://www.w3.org/2005/Atom}entry")
    item["items_count"]=len(entries); item["items"]=[]; item["xml_text"]=r.text
    for n in entries:
     entry={"title":(n.findtext("title") or "").strip(),"link":(n.findtext("link") or "").strip(),"pubDate":(n.findtext("pubDate") or "").strip(),"description":(n.findtext("description") or "").strip(),"guid":(n.findtext("guid") or "").strip()}
     item["items"].append(entry)
     if name=="news" and entry["link"]:
      try:
       dr=s.get(entry["link"],headers=HEADERS,timeout=(15,60),allow_redirects=True)
       from html.parser import HTMLParser
       from urllib.parse import urljoin
       class LP(HTMLParser):
        def __init__(self): super().__init__(); self.links=[]
        def handle_starttag(self,t,a):
         d=dict(a)
         if t=="a" and d.get("href"): self.links.append({"href":d["href"],"text":""})
        def handle_data(self,d):
         if self.links and not self.links[-1]["text"]: self.links[-1]["text"]=d.strip()
       lp=LP(); lp.feed(dr.text)
       att=[]
       for link in lp.links:
        href=(BASE+"/"+link["href"].lstrip("/")) if link["href"].startswith("Upload/") else urljoin(dr.url,link["href"])
        if any(href.lower().split("?")[0].endswith(ext) for ext in (".pdf",".doc",".docx",".xls",".xlsx",".jpg",".png",".zip")) or "download.dat" in href.lower():
         ar=s.get(href,headers=HEADERS,timeout=(15,60),allow_redirects=True)
         att.append({"url":href,"status":ar.status_code,"type":ar.headers.get("Content-Type",""),"bytes":len(ar.content),"is_pdf":ar.content.startswith(b"%PDF-")})
       entry["detail_status"]=dr.status_code; entry["detail_final_url"]=dr.url; entry["attachments"]=att
      except Exception as de: entry["detail_error"]=repr(de)
    item["valid_xml_feed"]=True
   except Exception as e: item["xml_error"]=str(e)
   results[name]=item
  except Exception as e: results[name]={"url":url,"error":repr(e)}
 report={"checked_at_utc":datetime.now(timezone.utc).isoformat(),"feeds":results}
 import os;os.makedirs("diagnostics",exist_ok=True)
 with open("diagnostics/esmao_real_feeds.json","w",encoding="utf-8") as f:json.dump(report,f,ensure_ascii=False,indent=2)
 print(json.dumps(results,ensure_ascii=False,indent=2))
if __name__=="__main__":main()
