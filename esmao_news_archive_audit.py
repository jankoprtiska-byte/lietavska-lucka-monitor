import json,re,calendar
from datetime import date,datetime,timedelta,timezone
from pathlib import Path
import requests
from bs4 import BeautifulSoup

BASE="https://lietavskalucka.esmao.sk/cms/novinky/zoznam"
OWNER="1323"
s=requests.Session()
s.headers.update({"User-Agent":"Mozilla/5.0 (compatible; LietavskaLuckaMonitor/1.0)"})
queries=[];all_items={}
def fetch_range(start,end,depth=0):
 params={"CompanyOwnerID":OWNER,"FromDate":start.isoformat(),"ToDate":end.isoformat()}
 r=s.get(BASE,params=params,timeout=60)
 soup=BeautifulSoup(r.text,"html.parser")
 items=[]
 for a in soup.find_all("a",href=True):
  href=a["href"]
  m=re.search(r"/cms/news/(\d+)",href)
  if not m:continue
  if href.startswith("/"):href="https://lietavskalucka.esmao.sk"+href
  ctx=a.parent.parent.get_text(" ",strip=True)[:800] if a.parent and a.parent.parent else a.get_text(" ",strip=True)
  dm=re.search(r"\b(\d{2}\.\d{2}\.\d{4})\b",ctx)
  item={"id":m.group(1),"title":a.get_text(" ",strip=True),"url":href,"date":dm.group(1) if dm else None,"context":ctx}
  items.append(item);all_items[item["id"]]=item
 unique={x["id"]:x for x in items}
 q={"from":start.isoformat(),"to":end.isoformat(),"status":r.status_code,"count":len(unique),"ids":list(unique),"split":False}
 queries.append(q)
 # 12 is the largest count observed in one response; split any range that reaches it.
 if len(unique)>=12 and start<end and depth<8:
  mid=start+(end-start)//2
  q["split"]=True
  fetch_range(start,mid,depth+1)
  fetch_range(mid+timedelta(days=1),end,depth+1)
for month in range(1,13):
 last=calendar.monthrange(2026,month)[1]
 fetch_range(date(2026,month,1),date(2026,month,last))
items=sorted(all_items.values(),key=lambda x:datetime.strptime(x["date"],"%d.%m.%Y") if x.get("date") else datetime.min,reverse=True)
out={"checked_at":datetime.now(timezone.utc).isoformat(),"source":BASE,"owner_id":OWNER,"year":2026,"date_range_queries":len(queries),"unique_news_items":len(items),"max_page_size_guard":12,"method":"Monthly date ranges; any response with 12 or more results is recursively split into halves to avoid silent pagination truncation.","items":items,"queries":queries}
Path("data/esmao_news_archive_inventory_2026.json").write_text(json.dumps(out,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
print(json.dumps({"year":2026,"date_range_queries":len(queries),"unique_news_items":len(items),"split_queries":sum(1 for q in queries if q["split"]),"items":[{"date":x["date"],"id":x["id"],"title":x["title"]} for x in items],"queries":queries},ensure_ascii=False,indent=2))
