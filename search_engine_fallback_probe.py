import json
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import quote_plus
import requests
from bs4 import BeautifulSoup

QUERIES=[
 "site:lietavskalucka.sk/oznamy-0.html",
 "site:lietavskalucka.sk/uradna-tabula-0.html",
 '"Stanovisko Cementárne k prašnosti" Lietavská Lúčka',
]
ENGINES={
 "duckduckgo_html":lambda q:"https://html.duckduckgo.com/html/?q="+quote_plus(q),
 "duckduckgo_lite":lambda q:"https://lite.duckduckgo.com/lite/?q="+quote_plus(q),
 "yahoo":lambda q:"https://search.yahoo.com/search?p="+quote_plus(q),
 "google":lambda q:"https://www.google.com/search?q="+quote_plus(q),
 "brave":lambda q:"https://search.brave.com/search?q="+quote_plus(q),
 "startpage":lambda q:"https://www.startpage.com/sp/search?query="+quote_plus(q),
}
s=requests.Session()
s.headers.update({"User-Agent":"Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 Chrome/130 Safari/537.36"})
results=[]
for engine,build in ENGINES.items():
 for q in QUERIES:
  item={"engine":engine,"query":q,"url":build(q)}
  try:
   r=s.get(item["url"],timeout=35)
   item.update({"status_code":r.status_code,"content_type":r.headers.get("Content-Type",""),"bytes":len(r.content),"final_url":r.url})
   soup=BeautifulSoup(r.text,"html.parser")
   text=soup.get_text(" ",strip=True)
   item["blocked"]=any(x in text.lower() for x in ["captcha","unusual traffic","verify you are human","automated requests"])
   links=[]
   for a in soup.find_all("a",href=True):
    href=a["href"]
    label=a.get_text(" ",strip=True)
    if label and href.startswith("http") and "lietavskalucka.sk" in href:
     links.append({"title":label[:300],"url":href})
   item["municipality_links"]=links[:20]
   item["municipality_link_count"]=len(links)
   item["text_preview"]=text[:700]
  except Exception as e:item["error"]=repr(e)
  results.append(item)
out={"checked_at":datetime.now(timezone.utc).isoformat(),"results":results}
Path("search_engine_fallback_probe.json").write_text(json.dumps(out,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
print(json.dumps(out,ensure_ascii=False,indent=2))
