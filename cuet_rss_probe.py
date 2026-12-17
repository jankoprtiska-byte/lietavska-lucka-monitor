#!/usr/bin/env python3
"""Probe CUET search and RSS discovery for Obec Lietavska Lucka."""
import json, re, time
from datetime import datetime, timezone
from html.parser import HTMLParser
from urllib.parse import urljoin
import requests

BASE = "https://cuet.slovensko.sk"
HEADERS = {"User-Agent": "Mozilla/5.0 (compatible; LietavskaLuckaMonitor/1.0)"}

class Parser(HTMLParser):
    def __init__(self):
        super().__init__(); self.links=[]; self.forms=[]; self.scripts=[]; self.inputs=[]
    def handle_starttag(self, tag, attrs):
        a=dict(attrs)
        if tag == "a" and a.get("href"): self.links.append({"text":"","href":a["href"]})
        if tag == "script" and a.get("src"): self.scripts.append(a["src"])
        if tag == "form": self.forms.append(a)
        if tag == "input": self.inputs.append({k:a.get(k) for k in ("name","id","type","value","placeholder") if a.get(k) is not None})
    def handle_data(self, data):
        if self.links and not self.links[-1]["text"]: self.links[-1]["text"]=data.strip()

def get(session,url):
    out={"url":url}
    try:
        r=session.get(url,headers=HEADERS,timeout=(15,45),allow_redirects=True)
        out.update(status=r.status_code,final_url=r.url,content_type=r.headers.get("Content-Type",""),bytes=len(r.content))
        if "html" in r.headers.get("Content-Type","").lower():
            p=Parser(); p.feed(r.text)
            out["links"]=[x for x in p.links if re.search(r"rss|feed|00648981|lietav",x["href"]+" "+x["text"],re.I)][:50]
            out["scripts"]=p.scripts
            out["forms"]=p.forms
            out["inputs"]=p.inputs
            out["body_excerpt"]=re.sub(r"\\s+"," ",r.text)[:1800]
            # capture RSS-related fragments, form actions and hidden identifiers
            out["rss_fragments"]=re.findall(r".{0,100}(?:RSS|rss|PublisherName|PublisherId|Zverejňovateľ).{0,180}",r.text,re.I)[:30]
    except Exception as e: out["error"]=repr(e)
    return out

def main():
    s=requests.Session()
    urls=[
      BASE+"/sk/Rss",
      BASE+"/sk/Rss?PublisherName=00648981",
      BASE+"/sk/Rss?PublisherName=Obec%20Lietavsk%C3%A1%20L%C3%BA%C4%8Dka",
      BASE+"/?PublisherName=00648981",
      BASE+"/?PublisherName=Obec%20Lietavsk%C3%A1%20L%C3%BA%C4%8Dka",
      BASE+"/sk/?PublisherName=00648981",
    ]
    results=[get(s,u) for u in urls]
    report={"checked_at_utc":datetime.now(timezone.utc).isoformat(),"target":{"name":"Obec Lietavská Lúčka","ico":"00648981"},"results":results}
    import os
    os.makedirs("diagnostics",exist_ok=True)
    with open("diagnostics/cuet_probe.json","w",encoding="utf-8") as f: json.dump(report,f,ensure_ascii=False,indent=2)
    for r in results:
      print(json.dumps({k:r.get(k) for k in ("url","status","final_url","content_type","bytes","error","links","scripts","forms","inputs","rss_fragments")},ensure_ascii=False))
if __name__=="__main__": main()
