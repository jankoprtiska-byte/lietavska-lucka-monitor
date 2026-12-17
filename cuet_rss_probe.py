#!/usr/bin/env python3
"""Probe CUET search and RSS discovery for Obec Lietavska Lucka."""
import json, re, time, html
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from html.parser import HTMLParser
from urllib.parse import urljoin
import requests

BASE = "https://cuet.slovensko.sk"
HEADERS = {"User-Agent": "Mozilla/5.0 (compatible; LietavskaLuckaMonitor/1.0)"}

class Parser(HTMLParser):
    def __init__(self):
        super().__init__(); self.links=[]; self.forms=[]; self.scripts=[]; self.inputs=[]; self.cards=[]; self._card_depth=0; self._card_text=""
    def handle_starttag(self, tag, attrs):
        a=dict(attrs)
        if tag == "div":
            if "resultItem" in a.get("class","").split():
                if self._card_depth==0: self._card_text=""
                self._card_depth+=1
            elif self._card_depth:
                self._card_depth+=1
        if tag == "a" and a.get("href"):
            self.links.append({"text":"","href":a["href"]})
            if self._card_depth: self._card_text+=" [LINK:"+a["href"]+"]"
        if tag == "script" and a.get("src"): self.scripts.append(a["src"])
        if tag == "form": self.forms.append(a)
        if tag == "input": self.inputs.append({k:a.get(k) for k in ("name","id","type","value","placeholder") if a.get(k) is not None})
    def handle_endtag(self, tag):
        if tag=="div" and self._card_depth:
            self._card_depth-=1
            if self._card_depth==0 and self._card_text.strip(): self.cards.append(re.sub(r"\\s+"," ",self._card_text).strip())
    def handle_data(self, data):
        if self.links and not self.links[-1]["text"]: self.links[-1]["text"]=data.strip()
        if self._card_depth: self._card_text+=data+" "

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
            out["body_excerpt"]=re.sub(r"\s+"," ",r.text)[:1800]
            out["document_result_fragments"]=re.findall(r".{0,180}(?:Zverejňovateľ|Zverejnené od|Názov dokumentu|metadataDocumentName|Žiaden dokument|Zobrazených).{0,260}",r.text,re.I|re.S)[:40]
            # capture RSS-related fragments, form actions and hidden identifiers
            out["rss_fragments"]=re.findall(r".{0,100}(?:RSS|rss|PublisherName|PublisherId|Zverejňovateľ).{0,180}",r.text,re.I)[:30]
            cards=re.findall(r'<div class="resultItem">(.*?)</div>\\s*</div>',r.text,re.I|re.S)
            out["result_card_count"]=len(re.findall(r'class="resultItem"',r.text,re.I))
            parts=re.split(r'<div class="resultItem">',r.text,flags=re.I)
            out["result_cards"]=[re.sub(r"\\s+"," ",html.unescape(re.sub(r"<[^>]+>"," ",part))).strip()[:1800] for part in parts[1:101]]
            out["document_detail_links"]=re.findall(r'href="(/sk/dokument/[^"]+)"',r.text,re.I)[:100]
            out["pagination_links"]=re.findall(r'href="([^"]*(?:page|strana|offset)[^"]*)"',r.text,re.I)[:50]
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
    # The institution search page exposes a dedicated POST form for the selected publisher.
    rss_action = None
    for page in results:
        for form in page.get("forms", []):
            if "RssFeed" in (form.get("action") or ""):
                rss_action = urljoin(BASE, form["action"])
                break
        if rss_action: break
    feed_checks=[]
    if rss_action:
        for method in ("POST", "GET"):
            item={"method":method,"url":rss_action}
            try:
                if method=="POST":
                    response=s.post(rss_action,data={},headers=HEADERS,timeout=(15,60),allow_redirects=True)
                else:
                    response=s.get(rss_action,headers=HEADERS,timeout=(15,60),allow_redirects=True)
                raw=response.content
                item.update(status=response.status_code,final_url=response.url,content_type=response.headers.get("Content-Type",""),bytes=len(raw),body_prefix=raw[:300].decode("utf-8","replace"))
                try:
                    root=ET.fromstring(raw)
                    item["xml_root"]=root.tag
                    entries=root.findall(".//item")+root.findall(".//{http://www.w3.org/2005/Atom}entry")
                    item["items_count"]=len(entries)
                    item["channel_title"]=root.findtext("./channel/title")
                    item["channel_description"]=root.findtext("./channel/description")
                    item["sample_items"]=[{tag:(node.findtext(tag) or "").strip() for tag in ("title","link","pubDate","description","guid")} for node in entries[:20]]
                    item["is_valid_feed"]=True
                    item["document_checks"]=[]
                    for node in entries[:20]:
                        doc_url=(node.findtext("link") or "").strip()
                        if not doc_url: continue
                        doc={"url":doc_url}
                        try:
                            dr=s.get(doc_url,headers=HEADERS,timeout=(15,60),allow_redirects=True)
                            doc.update(status=dr.status_code,final_url=dr.url,content_type=dr.headers.get("Content-Type",""),bytes=len(dr.content))
                            if "html" in dr.headers.get("Content-Type","").lower():
                                dp=Parser(); dp.feed(dr.text)
                                doc["links"]=dp.links[:100]
                                doc["title_match"]=re.findall(r"<title[^>]*>(.*?)</title>",dr.text,re.I|re.S)[:1]
                                doc["pdf_links"]=[urljoin(doc_url,x["href"]) for x in dp.links if re.search(r"\.pdf(?:$|[?#])",x["href"],re.I)]
                                doc["download_links"]=[urljoin(doc_url,x["href"]) for x in dp.links if x.get("text")=="Stiahnuť"]
                                doc["visible_text"]=re.sub(r"\s+"," ",re.sub(r"<[^>]+>"," ",dr.text))[:3500]
                                doc["attachment_checks"]=[]
                                for attachment_url in doc["download_links"]:
                                    try:
                                        ar=s.get(attachment_url,headers=HEADERS,timeout=(15,60),allow_redirects=True)
                                        doc["attachment_checks"].append({"url":attachment_url,"status":ar.status_code,"final_url":ar.url,"content_type":ar.headers.get("Content-Type",""),"bytes":len(ar.content),"magic":ar.content[:12].hex(),"is_pdf":ar.content.startswith(b"%PDF-")})
                                    except Exception as ae: doc["attachment_checks"].append({"url":attachment_url,"error":repr(ae)})
                        except Exception as e: doc["error"]=repr(e)
                        item["document_checks"].append(doc)
                except Exception as e:
                    item["xml_parse_error"]=str(e)
            except Exception as e: item["error"]=repr(e)
            feed_checks.append(item)
    else:
        feed_checks.append({"error":"No RssFeed form found in the institution search result."})
    # Inspect the public CUET client-side scripts for search/autocomplete endpoints.
    script_checks=[]
    for page in results:
        for src in page.get("scripts", []):
            su=urljoin(BASE,src)
            try:
                sr=s.get(su,headers=HEADERS,timeout=(15,45))
                js=sr.text
                endpoints=sorted(set(re.findall(r"""["']([^"' ]*(?:api|search|rss|publisher|document|autocomplete)[^"' ]*)["']""",js,re.I)))
                script_checks.append({"url":su,"status":sr.status_code,"content_type":sr.headers.get("Content-Type",""),"bytes":len(sr.content),"endpoint_strings":endpoints[:150],"keyword_fragments":re.findall(r".{0,100}(?:PublisherName|PublisherId|autocomplete|RssFeed|SearchDocument|SearchDocuments).{0,160}",js,re.I)[:60]})
            except Exception as e: script_checks.append({"url":su,"error":repr(e)})
    # Probe the CUET public search page with exact name variants and likely query terms.
    search_checks=[]
    search_base=[
      BASE+"/?PublisherName=Obec%20Lietavsk%C3%A1%20L%C3%BA%C4%8Dka",
      BASE+"/?PublisherName=Obec%20Lietavsk%C3%A1%20L%C3%BA%C4%8Dka%20(OVM)",
      BASE+"/?PublisherName=Technick%C3%A1%20schr%C3%A1nka%20Lietavsk%C3%A1%20L%C3%BA%C4%8Dka",
      BASE+"/?PublisherName=00648981",
      BASE+"/?AuthorName=Obec%20Lietavsk%C3%A1%20L%C3%BA%C4%8Dka",
      BASE+"/?DocumentName=Lietavsk%C3%A1%20L%C3%BA%C4%8Dka",
      BASE+"/?FullText=Lietavsk%C3%A1%20L%C3%BA%C4%8Dka",
      BASE+"/?FullText=Lietavsk%C3%A1%20L%C3%BA%C4%8Dka&DocumentPublishedFrom=01.01.2026&DocumentPublishedTo=31.12.2026",
      BASE+"/?FullText=ZZZNORESULTTEST20261217&DocumentPublishedFrom=01.01.2026&DocumentPublishedTo=31.12.2026",
      BASE+"/?FullText=Dube%C5%88&DocumentPublishedFrom=01.01.2026&DocumentPublishedTo=31.12.2026",
      BASE+"/?FullText=%22Lietavsk%C3%A1%20L%C3%BA%C4%8Dka%22&DocumentPublishedFrom=01.01.2026&DocumentPublishedTo=31.12.2026",
      BASE+"/?FullText=Lietavsk%C3%A1&DocumentPublishedFrom=01.01.2026&DocumentPublishedTo=31.12.2026",
    ]
    for su in search_base:
      search_checks.append(get(s,su))
    # Generate and test a second RSS feed for the technical mailbox publisher.
    tech_name="Technická schránka Lietavská Lúčka"
    tech_search=get(s,BASE+"/?PublisherName="+requests.utils.quote(tech_name))
    tech_cards=tech_search.get("document_detail_links",[])
    tech_feed_url=BASE+"/sk/Rss/RssFeed?PublisherName="+requests.utils.quote(tech_name)+"&PublisherId="
    tech_feed=get(s,tech_feed_url)
    try:
        tx=ET.fromstring(s.get(tech_feed_url,headers=HEADERS,timeout=(15,60)).content)
        tech_feed["rss_items"]=[{"title":(n.findtext("title") or "").strip(),"link":(n.findtext("link") or "").strip()} for n in tx.findall(".//item")]
        tech_feed["rss_items_count"]=len(tech_feed["rss_items"])
    except Exception as e: tech_feed["rss_parse_error"]=str(e)
    # Fetch all result pages for the technical mailbox publisher and the 2026 local full-text query.
    paginated_checks=[]
    for base_url in [
      BASE+"/?PublisherName="+requests.utils.quote(tech_name),
      BASE+"/?FullText="+requests.utils.quote("Lietavská Lúčka")+"&DocumentPublishedFrom=01.01.2026&DocumentPublishedTo=31.12.2026"
    ]:
      for page_no in range(1,8):
        page_url=base_url if page_no==1 else base_url+"&page="+str(page_no)
        page_result=get(s,page_url)
        paginated_checks.append({"url":page_url,"status":page_result.get("status"),"result_card_count":page_result.get("result_card_count"),"document_detail_links":page_result.get("document_detail_links",[]),"pagination_links":page_result.get("pagination_links",[]),"document_result_fragments":page_result.get("document_result_fragments",[]),"result_cards":page_result.get("result_cards",[])})
        if page_no>1 and not page_result.get("result_card_count"): break
    # Verify whether CUET full-text filtering is real and inspect a sample of matching document pages.
    fulltext_validation=[]
    for query_url in [
      BASE+"/?FullText="+requests.utils.quote("Lietavská Lúčka")+"&DocumentPublishedFrom=01.01.2026&DocumentPublishedTo=31.12.2026",
      BASE+"/?FullText="+requests.utils.quote("ZZZNORESULTTEST20261217")+"&DocumentPublishedFrom=01.01.2026&DocumentPublishedTo=31.12.2026",
      BASE+"/?FullText="+requests.utils.quote("Dubeň")+"&DocumentPublishedFrom=01.01.2026&DocumentPublishedTo=31.12.2026"
    ]:
      q=get(s,query_url)
      sample=[]
      for rel in q.get("document_detail_links",[])[:5]:
        du=urljoin(BASE,rel); item={"url":du}
        try:
          dr=s.get(du,headers=HEADERS,timeout=(15,60))
          text_page=re.sub(r"\\s+"," ",re.sub(r"<[^>]+>"," ",dr.text))
          item["status"]=dr.status_code
          item["page_text_contains_term"]="lietavsk" in text_page.lower() or "dubeň" in text_page.lower()
          item["page_excerpt"]=text_page[:1400]
          links=re.findall(r'href="([^"]+)"',dr.text,re.I)
          pdfs=[urljoin(BASE,x) for x in links if re.search(r"\\.pdf(?:$|[?#])",x,re.I)]
          item["pdf_urls"]=pdfs[:10]
          item["pdf_text_matches"]=[]
          for pu in pdfs[:1]:
            pr=s.get(pu,headers=HEADERS,timeout=(15,60))
            if pr.content.startswith(b"%PDF-"):
              try:
                import fitz
                pd=fitz.open(stream=pr.content,filetype="pdf")
                pt=" ".join(pg.get_text("text") or "" for pg in pd)
                item["pdf_text_matches"].append({"url":pu,"pdf_bytes":len(pr.content),"contains_lietavska_lucka":"lietavsk" in pt.lower(),"contains_duben":"dubeň" in pt.lower()})
                pd.close()
              except Exception as pe: item["pdf_text_matches"].append({"url":pu,"error":str(pe)})
        except Exception as e: item["error"]=repr(e)
        sample.append(item)
      fulltext_validation.append({"query_url":query_url,"result_count":q.get("result_card_count"),"detail_links_count":len(q.get("document_detail_links",[])),"samples":sample})
    report={"checked_at_utc":datetime.now(timezone.utc).isoformat(),"target":{"name":"Obec Lietavská Lúčka","ico":"00648981"},"rss_action":rss_action,"technical_mailbox_search":tech_search,"technical_mailbox_feed":tech_feed,"paginated_checks":paginated_checks,"fulltext_validation":fulltext_validation,"feed_checks":feed_checks,"script_checks":script_checks,"search_checks":search_checks,"results":results}
    import os
    os.makedirs("diagnostics",exist_ok=True)
    with open("diagnostics/cuet_probe.json","w",encoding="utf-8") as f: json.dump(report,f,ensure_ascii=False,indent=2)
    print("FULLTEXT VALIDATION:",json.dumps(fulltext_validation,ensure_ascii=False,indent=2))
    print("TECHNICAL MAILBOX:",json.dumps({"search":tech_search,"feed":tech_feed,"pages":paginated_checks},ensure_ascii=False,indent=2))
    print("SCRIPT CHECKS:", json.dumps(script_checks,ensure_ascii=False,indent=2))
    print("SEARCH CHECKS:", json.dumps([{k:x.get(k) for k in ("url","status","final_url","content_type","bytes","error","document_result_fragments","links")} for x in search_checks],ensure_ascii=False,indent=2))
    print("RSS ACTION:", rss_action)
    print("FEED CHECKS:", json.dumps(feed_checks,ensure_ascii=False,indent=2))
    for r in results:
      print(json.dumps({k:r.get(k) for k in ("url","status","final_url","content_type","bytes","error","links","scripts","forms","inputs","rss_fragments")},ensure_ascii=False))
if __name__=="__main__": main()
