import json
from datetime import datetime, timezone
from pathlib import Path
import requests

BASE="https://verejnystat.sk"
URLS=[
 ("subject",f"{BASE}/api/v1/subjekt/00648981"),
 ("contracts_2026",f"{BASE}/api/v1/subjekt/00648981/zmluvy?rola=objednavatel&rok=2026&strana=1&na_stranu=100"),
 ("contracts_2026_page2",f"{BASE}/api/v1/subjekt/00648981/zmluvy?rola=objednavatel&rok=2026&strana=2&na_stranu=100"),
 ("contracts_as_supplier_2026",f"{BASE}/api/v1/subjekt/00648981/zmluvy?rola=dodavatel&rok=2026&strana=1&na_stranu=100"),
 ("invoices_2026_guess",f"{BASE}/api/v1/subjekt/00648981/faktury?rok=2026&strana=1&na_stranu=100"),
 ("orders_2026_guess",f"{BASE}/api/v1/subjekt/00648981/objednavky?rok=2026&strana=1&na_stranu=100"),
 ("procurement_2026_guess",f"{BASE}/api/v1/subjekt/00648981/zakazky?rok=2026&strana=1&na_stranu=100"),
 ("search",f"{BASE}/api/v1/hladat?q=00648981&limit=10"),
 ("invoices_page",f"{BASE}/faktury"),
 ("invoices_by_payer",f"{BASE}/faktury?platitel=00648981"),
 ("invoices_q_ico",f"{BASE}/faktury?q=00648981"),
 ("invoices_q_and_payer",f"{BASE}/faktury?q=00648981&platitel=00648981"),
]
s=requests.Session()
s.headers.update({"User-Agent":"Mozilla/5.0 (compatible; LietavskaLuckaMonitor/1.0)","Accept":"application/json"})
results=[]
for name,url in URLS:
 item={"name":name,"url":url}
 try:
  r=s.get(url,timeout=45)
  item.update({"status_code":r.status_code,"final_url":r.url,"content_type":r.headers.get("Content-Type",""),"bytes":len(r.content)})
  if name.startswith("invoices_") and name!="invoices_2026_guess":
   from bs4 import BeautifulSoup
   soup=BeautifulSoup(r.text,"html.parser")
   item["title"]=soup.title.get_text(" ",strip=True) if soup.title else None
   item["inputs"]=[{"name":x.get("name"),"id":x.get("id"),"placeholder":x.get("placeholder"),"type":x.get("type")} for x in soup.find_all("input")]
   item["selects"]=[{"name":x.get("name"),"id":x.get("id")} for x in soup.find_all("select")]
   item["api_paths"]=list(dict.fromkeys(__import__("re").findall(r"/api/v1/[A-Za-z0-9_/?=&.-]+",r.text)))[:30]
   item["has_ico"]="00648981" in r.text
   page_text=soup.get_text(" ",strip=True)
   item["contains_municipality"]="Lietavská Lúčka" in page_text
   item["rows"]=[row.get_text(" ",strip=True) for row in soup.find_all("tr") if "Lietavská Lúčka" in row.get_text(" ",strip=True)][:20]
   item["page_text_preview"]=page_text[:2500]
   item["preview"]=r.text[:1000]
   results.append(item)
   continue
  try:
   data=r.json()
   item["json_valid"]=True
   item["data"]=data
   if isinstance(data,dict):
    item["top_level_keys"]=list(data.keys())
    for k,v in data.items():
     if isinstance(v,list): item[k+"_count"]=len(v)
  except Exception:
   item["json_valid"]=False
   item["preview"]=r.text[:1500]
 except Exception as e:item["error"]=repr(e)
 results.append(item)
out={"checked_at":datetime.now(timezone.utc).isoformat(),"results":results}
Path("verejnystat_api_probe.json").write_text(json.dumps(out,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
print(json.dumps([{"name":x["name"],"status":x.get("status_code"),"content_type":x.get("content_type"),"bytes":x.get("bytes"),"json_valid":x.get("json_valid"),"keys":x.get("top_level_keys"),"error":x.get("error")} for x in results],ensure_ascii=False,indent=2))
