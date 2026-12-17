#!/usr/bin/env python3
"""Test every RSS feed linked from the official Lietavska Lucka RSS catalogue."""
import concurrent.futures
import json
import re
import urllib.parse
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from pathlib import Path

import requests

OUT=Path("diagnostics")
OUT.mkdir(exist_ok=True)
FEEDS=[
 ("firms_services","Firmy a služby","8_atom"),
 ("culture_sport","Kultúra a šport","3_atom"),
 ("projects","Oznamy - Projekty","1_atom_1402"),
 ("municipal_announcements","Oznamy - Oznamy obce Lietavská Lúčka","1_atom_1403"),
 ("event_invitations","Oznamy - Pozvánky na podujatia","1_atom_1404"),
 ("noticeboard","Oznamy - Úradná tabuľa","1_atom_2725"),
 ("waste_collection","Vývoz odpadu","17_atom"),
 ("vzn","VZN","4_atom"),
 ("council_sessions","Zasadania","5_atom"),
 ("page_changes","Zmeny na stránkach","7_atom"),
 ("contracts_orders_invoices","Zmluvy, objednávky, faktúry","12_atom"),
]
HOSTS=["https://www.lietavskalucka.sk","https://lietavskalucka.sk"]
HEADERS={
 "User-Agent":"Mozilla/5.0 (compatible; LietavskaLuckaRSSAudit/1.0)",
 "Accept":"application/atom+xml,application/rss+xml,application/xml,text/xml,*/*",
 "Referer":"https://www.lietavskalucka.sk/rss.html",
}
def inspect_one(item):
 key,label,feed_id,host=item
 url=f"{host}/get_rss.php?id={urllib.parse.quote(feed_id)}"
 row={"key":key,"label":label,"feed_id":feed_id,"url":url,"status":"failed"}
 try:
  r=requests.get(url,headers=HEADERS,timeout=(10,25),allow_redirects=True)
  body=r.content
  row.update({"http_status":r.status_code,"final_url":r.url,"content_type":r.headers.get("content-type",""),"bytes":len(body)})
  preview=body[:2000].decode("utf-8",errors="replace")
  challenge=("/verify" in r.url.lower() or "hcaptcha" in preview.lower() or "captcha" in preview.lower())
  row["challenge_detected"]=challenge
  if challenge:
   row["status"]="blocked_by_captcha"
  else:
   try:
    root=ET.fromstring(body)
    items=root.findall(".//item")
    if not items:
     ns={"a":"http://www.w3.org/2005/Atom"}
     items=root.findall(".//a:entry",ns)
     titles=[(x.findtext("a:title",default="",namespaces=ns) or "").strip() for x in items]
    else:
     titles=[(x.findtext("title") or "").strip() for x in items]
    row.update({"status":"xml_feed_ok","root_tag":root.tag,"item_count":len(items),"sample_titles":titles[:5]})
   except Exception as exc:
    row.update({"status":"not_xml","parse_error":f"{type(exc).__name__}: {exc}","preview":preview[:500]})
 except Exception as exc:
  row["error"]=f"{type(exc).__name__}: {exc}"
 return row

def main():
 tasks=[(k,l,i,h) for h in HOSTS for k,l,i in FEEDS]
 with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool:
  results=list(pool.map(inspect_one,tasks))
 results.sort(key=lambda x:(x["key"],x["url"]))
 report={
  "checked_at_utc":datetime.now(timezone.utc).isoformat(),
  "catalogue_url":"https://www.lietavskalucka.sk/rss.html",
  "feed_definitions":[{"key":k,"label":l,"feed_id":i} for k,l,i in FEEDS],
  "host_variants":HOSTS,
  "tested":len(results),
  "xml_feed_ok":sum(x["status"]=="xml_feed_ok" for x in results),
  "blocked_by_captcha":sum(x["status"]=="blocked_by_captcha" for x in results),
  "not_xml":sum(x["status"]=="not_xml" for x in results),
  "failed":sum(x["status"]=="failed" for x in results),
  "results":results,
  "complete":all(x["status"]=="xml_feed_ok" for x in results),
  "note":"This probe only checks official RSS endpoints; it does not bypass CAPTCHA. A working feed is supplementary until its coverage is reconciled with the official page."
 }
 (OUT/"municipality_official_rss_probe.json").write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8")
 print(json.dumps({k:report[k] for k in ("tested","xml_feed_ok","blocked_by_captcha","not_xml","failed","complete")},ensure_ascii=False))
 for x in results: print(json.dumps({k:x.get(k) for k in ("key","url","status","http_status","final_url","item_count","error")},ensure_ascii=False))
 if report["xml_feed_ok"]==0: raise SystemExit("No official RSS feed was accessible.")

if __name__=="__main__": main()

# Trigger first complete RSS endpoint audit.
