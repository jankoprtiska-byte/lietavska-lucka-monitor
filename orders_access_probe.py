import json,re
from datetime import datetime,timezone
from pathlib import Path
import requests
from bs4 import BeautifulSoup

BASE="https://www.lietavskalucka.sk"
TARGETS=[
 ("orders_main",BASE+"/objednavky.html"),
 ("orders_page2",BASE+"/module_page/420994/1/objednavky.html"),
 ("orders_export",BASE+"/export_others_pdf.php?idm=420994&lim=0%2C25"),
 ("orders_search",BASE+"/module_page/420994/1/objednavky.html?search=1"),
 ("orders_home_http","http://www.lietavskalucka.sk/objednavky.html"),
]
s=requests.Session()
s.headers.update({"User-Agent":"Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 Chrome/130 Safari/537.36","Accept":"text/html,application/xhtml+xml,application/pdf,*/*"})
results=[]
for name,url in TARGETS:
 item={"name":name,"url":url}
 try:
  r=s.get(url,timeout=60,allow_redirects=True)
  item.update({"status":r.status_code,"final_url":r.url,"content_type":r.headers.get("Content-Type",""),"bytes":len(r.content)})
  low=r.text[:100000].lower() if "text" in r.headers.get("Content-Type","") or "html" in r.headers.get("Content-Type","") else ""
  item["hcaptcha"]=any(x in low for x in ["hcaptcha","verify?redirect","security verification"])
  if "html" in r.headers.get("Content-Type",""):
   soup=BeautifulSoup(r.text,"html.parser")
   item["title"]=soup.title.get_text(" ",strip=True) if soup.title else None
   item["text_preview"]=soup.get_text(" ",strip=True)[:3500]
   item["links"]=[{"text":a.get_text(" ",strip=True)[:100],"href":a.get("href")} for a in soup.find_all("a",href=True) if any(k in (a.get_text(" ",strip=True)+" "+a["href"]).lower() for k in ["objednav","export","ďalš","ďal","2"])][:50]
   item["forms"]=[{"action":x.get("action"),"method":x.get("method"),"inputs":[{"name":i.get("name"),"type":i.get("type"),"value":i.get("value")} for i in x.find_all("input")]} for x in soup.find_all("form")]
 except Exception as e:item["error"]=repr(e)
 results.append(item)
out={"checked_at":datetime.now(timezone.utc).isoformat(),"results":results}
Path("orders_access_probe.json").write_text(json.dumps(out,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
print(json.dumps([{"name":x["name"],"status":x.get("status"),"final_url":x.get("final_url"),"content_type":x.get("content_type"),"bytes":x.get("bytes"),"hcaptcha":x.get("hcaptcha"),"title":x.get("title"),"preview":x.get("text_preview","")[:250]} for x in results],ensure_ascii=False,indent=2))

# Trigger probe after workflow registration.
