import json,re,html
from datetime import datetime,timezone
from html.parser import HTMLParser
import requests
BASE="https://lietavskalucka.esmao.sk"
class P(HTMLParser):
 def __init__(self): super().__init__(); self.links=[]; self.title=False; self.title_text=""
 def handle_starttag(self,t,a):
  d=dict(a)
  if t=="a" and d.get("href"): self.links.append({"href":d["href"],"text":""})
  if t=="title": self.title=True
 def handle_endtag(self,t):
  if t=="title": self.title=False
 def handle_data(self,d):
  if self.title: self.title_text+=d
  if self.links and not self.links[-1]["text"]: self.links[-1]["text"]=d.strip()
def main():
 s=requests.Session(); rows=[]
 paths=["/rss","/rss/","/rss/uradna-tabula","/rss/aktuality","/rss/spravy","/rss/uradna-tabula.xml","/rss/uradna-tabula.rss","/rss/aktuality.xml","/rss/aktuality.rss","/sitemap.xml","/sitemap"]
 headers=[
  {"Accept":"application/rss+xml, application/atom+xml, application/xml, text/xml, */*"},
  {"Accept":"text/html,application/xhtml+xml,*/*"}
 ]
 for path in paths:
  for h in headers[:1]:
   try:
    r=s.get(BASE+path,headers={"User-Agent":"Mozilla/5.0",**h},timeout=(12,45),allow_redirects=True)
    row={"url":BASE+path,"status":r.status_code,"final":r.url,"type":r.headers.get("Content-Type"),"bytes":len(r.content),"prefix":r.text[:3000]}
    if "html" in (row["type"] or ""):
     p=P();p.feed(r.text);row["title"]=p.title_text;row["links"]=p.links[:100]
    if "xml" in (row["type"] or "") or "sitemap" in path:
     row["locs"]=re.findall(r"<loc>(.*?)</loc>",r.text,re.I)[:200]
    rows.append(row)
   except Exception as e: rows.append({"url":BASE+path,"error":repr(e)})
 import os;os.makedirs("diagnostics",exist_ok=True)
 with open("diagnostics/esmao_rss_detail.json","w",encoding="utf-8") as f:json.dump({"checked":datetime.now(timezone.utc).isoformat(),"rows":rows},f,ensure_ascii=False,indent=2)
 for r in rows: print(json.dumps({k:r.get(k) for k in ("url","status","final","type","bytes","title","links","locs","error","prefix")},ensure_ascii=False))
if __name__=="__main__":main()
