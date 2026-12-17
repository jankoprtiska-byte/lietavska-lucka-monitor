import json,re,io,zipfile,hashlib,subprocess
from datetime import datetime,timezone
from pathlib import Path
from urllib.parse import urljoin
import requests,fitz,docx,openpyxl,xlrd,xml.etree.ElementTree as ET
from bs4 import BeautifulSoup

PAGE="https://www.pravenec.sk/zverejnovanie/tlaciva/"
s=requests.Session()
s.headers.update({"User-Agent":"Mozilla/5.0 (compatible; LietavskaLuckaMonitor/1.0)"})
page=s.get(PAGE,timeout=60)
soup=BeautifulSoup(page.text,"html.parser")
links=[]
for a in soup.find_all("a",href=True):
 if "download.php?file=" not in a["href"]:continue
 href=urljoin(PAGE,a["href"])
 parent=a.parent.get_text(" ",strip=True) if a.parent else a.get_text(" ",strip=True)
 grand=a.parent.parent.get_text(" ",strip=True) if a.parent and a.parent.parent else parent
 links.append({"title":a.get_text(" ",strip=True),"url":href,"context":grand[:700],"parent_text":parent[:500]})
unique={x["url"]:x for x in links}
results=[]
for n,d in enumerate(unique.values(),1):
 rec=dict(d)
 try:
  r=s.get(d["url"],timeout=90,allow_redirects=True)
  b=r.content
  rec.update({"status":r.status_code,"content_type":r.headers.get("Content-Type",""),"bytes":len(b),"sha256":hashlib.sha256(b).hexdigest(),"final_url":r.url})
  if b.startswith(b"%PDF-"):
   pdf=fitz.open(stream=b,filetype="pdf");texts=[p.get_text("text") for p in pdf]
   rec.update({"format":"pdf","pages":len(texts),"text_chars":sum(len(x) for x in texts),"text_preview":"\n".join(texts)[:3000],"extraction":"pymupdf"})
  elif b.startswith(b"PK\x03\x04"):
   with zipfile.ZipFile(io.BytesIO(b)) as z:
    names=z.namelist()
    if "word/document.xml" in names:
     root=ET.fromstring(z.read("word/document.xml"));txt=" ".join(x.text or "" for x in root.iter() if x.tag.endswith("}t"));rec.update({"format":"docx","text_chars":len(txt),"text_preview":txt[:3000],"extraction":"word-xml"})
    elif "xl/workbook.xml" in names:
     wb=openpyxl.load_workbook(io.BytesIO(b),read_only=True,data_only=True);parts=[]
     for ws in wb.worksheets:
      for row in ws.iter_rows(values_only=True):
       vals=[str(v) for v in row if v is not None]
       if vals:parts.append(" | ".join(vals))
     txt="\n".join(parts);rec.update({"format":"xlsx","text_chars":len(txt),"text_preview":txt[:3000],"extraction":"openpyxl"})
    elif "content.xml" in names:
     root=ET.fromstring(z.read("content.xml"));txt="\n".join("".join(p.itertext()).strip() for p in root.iter() if p.tag.endswith("}p") and "".join(p.itertext()).strip());rec.update({"format":"odt","text_chars":len(txt),"text_preview":txt[:3000],"extraction":"odt-xml"})
    else:rec.update({"format":"zip","zip_entries":names[:20]})
  elif b.startswith(bytes.fromhex("D0CF11E0A1B11AE1")):
   if "xls" in d["context"].lower() or "xls" in d["title"].lower():
    wb=xlrd.open_workbook(file_contents=b);parts=[]
    for ws in wb.sheets():
     for row in range(ws.nrows):
      vals=[str(v) for v in ws.row_values(row) if str(v).strip()]
      if vals:parts.append(" | ".join(vals))
    txt="\n".join(parts);rec.update({"format":"xls","text_chars":len(txt),"text_preview":txt[:3000],"extraction":"xlrd"})
   else:
    Path("/tmp/mirror.doc").write_bytes(b);p=subprocess.run(["antiword","/tmp/mirror.doc"],capture_output=True,text=True,timeout=30);txt=p.stdout;rec.update({"format":"doc","text_chars":len(txt),"text_preview":txt[:3000],"extraction":"antiword","returncode":p.returncode})
  else:rec.update({"format":"unknown","signature":b[:20].hex(),"preview":r.text[:300] if "text" in r.headers.get("Content-Type","") else None})
 except Exception as e:rec["error"]=repr(e)
 results.append(rec)
 print(json.dumps({"n":n,"title":rec["title"],"status":rec.get("status"),"format":rec.get("format"),"bytes":rec.get("bytes"),"text_chars":rec.get("text_chars"),"error":rec.get("error")},ensure_ascii=False),flush=True)
out={"checked_at":datetime.now(timezone.utc).isoformat(),"source_page":PAGE,"page_status":page.status_code,"page_bytes":len(page.content),"discovered_links":len(links),"unique_files":len(unique),"files_with_text":sum(1 for x in results if x.get("text_chars",0)>0),"results":results}
Path("data/pravenec_forms_mirror_audit_2026-12-17.json").write_text(json.dumps(out,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")

# Trigger one-time public mirror forms audit.
