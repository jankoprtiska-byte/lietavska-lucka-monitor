import json,re
from datetime import datetime,timezone
from pathlib import Path
import requests
from bs4 import BeautifulSoup

BASE="https://lietavskalucka.esmao.sk/cms/novinky/zoznam"
OWNER="1323"
queries=[]
def add(name,frm,to,page=None,fmt="iso"):
 p={"CompanyOwnerID":OWNER}
 if frm:p["FromDate"]=frm if fmt=="iso" else frm
 if to:p["ToDate"]=to if fmt=="iso" else to
 if page is not None:p["Page"]=str(page)
 queries.append({"name":name,"params":p})
add("2026_Q1","2026-01-01","2026-03-31")
add("2026_Q2","2026-04-01","2026-06-30")
add("2026_Q3","2026-07-01","2026-09-30")
add("2026_Q4","2026-10-01","2026-12-31")
add("2026_full","2026-01-01","2026-12-31")
add("2026_full_page2","2026-01-01","2026-12-31",2)
add("2026_Q1_page2","2026-01-01","2026-03-31",2)
add("2026_Q2_page2","2026-04-01","2026-06-30",2)
add("2026_Q3_page2","2026-07-01","2026-09-30",2)
add("2026_Q4_page2","2026-10-01","2026-12-31",2)
add("2025_full","2025-01-01","2025-12-31")
add("2024_full","2024-01-01","2024-12-31")
add("2026_full_dmy","01.01.2026","31.12.2026",fmt="dmy")
s=requests.Session()
s.headers.update({"User-Agent":"Mozilla/5.0 (compatible; LietavskaLuckaMonitor/1.0)"})
results=[]
for q in queries:
 rec={"name":q["name"],"params":q["params"]}
 try:
  r=s.get(BASE,params=q["params"],timeout=60)
  rec.update({"status":r.status_code,"final_url":r.url,"bytes":len(r.content)})
  soup=BeautifulSoup(r.text,"html.parser")
  rec["title"]=soup.title.get_text(" ",strip=True) if soup.title else None
  rec["news_items"]=[]
  for a in soup.find_all("a",href=True):
   href=a["href"]
   if "/cms/news/" not in href:continue
   if href.startswith("/"):href="https://lietavskalucka.esmao.sk"+href
   ctx=a.parent.parent.get_text(" ",strip=True)[:600] if a.parent and a.parent.parent else a.get_text(" ",strip=True)
   rec["news_items"].append({"id":re.search(r"/cms/news/(\d+)",href).group(1) if re.search(r"/cms/news/(\d+)",href) else None,"title":a.get_text(" ",strip=True),"url":href,"context":ctx})
  rec["news_items"]=list({x["id"]:x for x in rec["news_items"]}.values())
  rec["pagination_links"]=[{"text":a.get_text(" ",strip=True),"href":a.get("href")} for a in soup.select(".pagination-element a[href]")]
 except Exception as e:rec["error"]=repr(e)
 results.append(rec)
out={"checked_at":datetime.now(timezone.utc).isoformat(),"source":BASE,"queries_tested":len(queries),"unique_news_ids":len({x["id"] for q in results for x in q.get("news_items",[]) if x.get("id")}),"results":results}
Path("esmao_news_archive_audit.json").write_text(json.dumps(out,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
summary=[{"name":x["name"],"status":x.get("status"),"count":len(x.get("news_items",[])),"items":[{"id":i["id"],"title":i["title"],"context":i["context"][:160]} for i in x.get("news_items",[])],"pagination":x.get("pagination_links",[])} for x in results]
print(json.dumps({"unique_news_ids":out["unique_news_ids"],"summary":summary},ensure_ascii=False,indent=2))

# Trigger one-time eSMAO archive audit after workflow registration.
