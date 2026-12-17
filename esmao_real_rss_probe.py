import json,requests,xml.etree.ElementTree as ET
from datetime import datetime,timezone
BASE="https://lietavskalucka.esmao.sk"
HEADERS={"User-Agent":"Mozilla/5.0 (compatible; LietavskaLuckaMonitor/1.0)","Accept":"application/rss+xml, application/atom+xml, application/xml, text/xml, */*"}
FEEDS={
 "noticeboard":"/rss/noticeboard/1323?slug=obec-lietavska-lucka",
 "news":"/rss/news/1323?slug=obec-lietavska-lucka",
 "activity":"/rss/activity/1323?slug=obec-lietavska-lucka",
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
    item["items_count"]=len(entries); item["items"]=[]
    for n in entries:
     entry={"title":(n.findtext("title") or "").strip(),"link":(n.findtext("link") or "").strip(),"pubDate":(n.findtext("pubDate") or "").strip(),"description":(n.findtext("description") or "").strip(),"guid":(n.findtext("guid") or "").strip()}
     item["items"].append(entry)
    item["valid_xml_feed"]=True
   except Exception as e: item["xml_error"]=str(e)
   results[name]=item
  except Exception as e: results[name]={"url":url,"error":repr(e)}
 report={"checked_at_utc":datetime.now(timezone.utc).isoformat(),"feeds":results}
 import os;os.makedirs("diagnostics",exist_ok=True)
 with open("diagnostics/esmao_real_feeds.json","w",encoding="utf-8") as f:json.dump(report,f,ensure_ascii=False,indent=2)
 print(json.dumps(results,ensure_ascii=False,indent=2))
if __name__=="__main__":main()
