#!/usr/bin/env python3
"""Probe public search-engine RSS as a supplementary index for the municipal website.
This does not bypass CAPTCHA and is not treated as a complete site crawl.
"""
import json
import time
from html.parser import HTMLParser
import urllib.parse
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from pathlib import Path

import requests

OUT=Path("diagnostics")
OUT.mkdir(exist_ok=True)
HEADERS={"User-Agent":"Mozilla/5.0 (compatible; LietavskaLuckaPublicIndexProbe/1.0)"}
QUERIES=[
    "site:lietavskalucka.sk",
    "site:lietavskalucka.sk/oznamy-0.html",
    "site:lietavskalucka.sk/uradna-tabula-0.html",
    "site:lietavskalucka.sk/zasadnutie",
    "site:lietavskalucka.sk/download_file_f.php",
]
ENGINES={
    "bing":"https://www.bing.com/search?format=rss&q=",
    "google_news":"https://news.google.com/rss/search?q=",
}

def parse_feed(content):
    root=ET.fromstring(content)
    items=[]
    for node in root.findall(".//item"):
        items.append({
            "title": (node.findtext("title") or "").strip(),
            "link": (node.findtext("link") or "").strip(),
            "description": (node.findtext("description") or "").strip(),
            "pub_date": (node.findtext("pubDate") or "").strip(),
        })
    # Atom fallback
    ns={"a":"http://www.w3.org/2005/Atom"}
    if not items:
        for node in root.findall(".//a:entry",ns):
            link=node.find("a:link",ns)
            items.append({
                "title":(node.findtext("a:title",default="",namespaces=ns) or "").strip(),
                "link":link.attrib.get("href","") if link is not None else "",
                "description":(node.findtext("a:summary",default="",namespaces=ns) or "").strip(),
                "pub_date":(node.findtext("a:published",default="",namespaces=ns) or "").strip(),
            })
    return root.tag,items

class ResultParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.links=[]
        self.active=False
        self.current=None
    def handle_starttag(self,tag,attrs):
        attrs=dict(attrs)
        if tag=="a" and attrs.get("href"):
            classes=attrs.get("class","")
            if "result__a" in classes or "heading-serpresult" in classes or "snippet-title" in classes:
                self.active=True
                self.current={"title":"","link":attrs["href"]}
    def handle_data(self,data):
        if self.active and self.current is not None:
            self.current["title"]+=data
    def handle_endtag(self,tag):
        if tag=="a" and self.active and self.current is not None:
            self.links.append(self.current)
            self.current=None
            self.active=False

def probe_html_engine(engine,url):
    row={"engine":engine,"url":url,"status":"failed","items":[]}
    try:
        response=requests.get(url,headers=HEADERS,timeout=(8,15))
        row["http_status"]=response.status_code
        row["content_type"]=response.headers.get("content-type","")
        response.raise_for_status()
        parser=ResultParser()
        parser.feed(response.text)
        row["items"]=[x for x in parser.links if "lietavskalucka.sk" in x.get("link","").lower()]
        row["item_count"]=len(row["items"])
        row["status"]="relevant_results" if row["items"] else "no_relevant_results"
    except Exception as exc:
        row["error"]=f"{type(exc).__name__}: {exc}"
    return row

def main():
    report={"checked_at_utc":datetime.now(timezone.utc).isoformat(),"scope":"Supplementary public search-engine RSS index probe; not a full crawl","results":[],"complete":False}
    for engine,base in ENGINES.items():
        for query in QUERIES:
            url=base+urllib.parse.quote(query)
            row={"engine":engine,"query":query,"url":url,"status":"failed","items":[]}
            try:
                response=requests.get(url,headers=HEADERS,timeout=(15,45))
                row["http_status"]=response.status_code
                row["content_type"]=response.headers.get("content-type","")
                response.raise_for_status()
                root_tag,items=parse_feed(response.content)
                row["root_tag"]=root_tag
                row["items"]=items
                row["item_count"]=len(items)
                row["status"]="rss_ok"
            except Exception as exc:
                row["error"]=f"{type(exc).__name__}: {exc}"
            report["results"].append(row)
            print(json.dumps({k:v for k,v in row.items() if k not in ("items","url")},ensure_ascii=False),flush=True)
            time.sleep(1)
    html_results=[]
    for query in QUERIES:
        q=urllib.parse.quote(query)
        html_results.append(probe_html_engine("duckduckgo_html","https://html.duckduckgo.com/html/?q="+q))
        html_results.append(probe_html_engine("brave_html","https://search.brave.com/search?q="+q+"&source=web"))
    report["html_search_results"]=html_results
    report["html_search_successes"]=sum(r["status"]=="relevant_results" for r in html_results)
    report["successful_feeds"]=sum(r["status"]=="rss_ok" for r in report["results"])
    report["total_feeds"]=len(report["results"])
    report["total_indexed_items"]=sum(r.get("item_count",0) for r in report["results"])
    report["complete"]=report["successful_feeds"]==report["total_feeds"]
    report["note"]="Search results are supplementary and can be incomplete or stale. They do not replace the official archive or direct document verification."
    (OUT/"municipality_search_index_probe.json").write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8")
    print(json.dumps({k:report[k] for k in ("successful_feeds","total_feeds","total_indexed_items","html_search_successes","complete")},ensure_ascii=False))
    if report["successful_feeds"]==0:
        raise SystemExit("No public search RSS endpoint was accessible.")

if __name__=="__main__":
    main()

# Trigger the first live run of the public search-index probe.
