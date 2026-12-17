import json,re,io,zipfile,hashlib,subprocess,unicodedata
from datetime import datetime,timezone
from pathlib import Path
from urllib.parse import urljoin
import requests,fitz,docx,openpyxl,xlrd,xml.etree.ElementTree as ET
from bs4 import BeautifulSoup

PAGE="https://www.tuzina.sk/stavebny-urad.html"
s=requests.Session()
s.headers.update({"User-Agent":"Mozilla/5.0 (compatible; LietavskaLuckaMonitor/1.0)"})
page=s.get(PAGE,timeout=60)
soup=BeautifulSoup(page.text,"html.parser")
links=[]
for a in soup.find_all("a",href=True):
 href=urljoin(PAGE,a["href"])
 if "download.php?file=" not in href and "download_file_f.php" not in href and not re.search(r"\.(pdf|docx?|odt|rtf|xlsx?|xls)(?:\?|$)",href,re.I):continue
 parent=a.parent.get_text(" ",strip=True) if a.parent else a.get_text(" ",strip=True)
 grand=a.parent.parent.get_text(" ",strip=True) if a.parent and a.parent.parent else parent
 links.append({"title":a.get_text(" ",strip=True),"url":href,"context":grand[:700],"parent_text":parent[:500]})
unique={x["url"]:x for x in links}
official=json.loads(Path("data/official_auxiliary_documents_inventory_2026-12-17.json").read_text(encoding="utf-8"))
def norm(x):
 x=unicodedata.normalize("NFD",x.lower())
 x="".join(c for c in x if unicodedata.category(c)!="Mn")
 return re.sub(r"[^a-z0-9]","",x)
orig=[]
for d in official["documents"]:
 if d["source_title"].lower().startswith("tlaciva"):
  name=(d.get("title_attribute") or d.get("link_text") or "").split(",")[0]
  base=re.sub(r"\.(pdf|docx?|odt|xlsx?|xls)$","",name,flags=re.I)
  orig.append((d["file_id"],name,norm(base)))
results=[]
for n,d in enumerate(unique.values(),1):
 rec=dict(d)
 try:
  r=s.get(d["url"],timeout=90,allow_redirects=True);b=r.content
  rec.update({"status":r.status_code,"content_type":r.headers.get("Content-Type",""),"bytes":len(b),"sha256":hashlib.sha256(b).hexdigest(),"final_url":r.url})
  fname=(d["title"]+" "+d["context"]).lower()
  ext=re.search(r"\.(pdf|docx?|odt|rtf|xlsx?|xls)\b",fname,re.I)
  ext=ext.group(1).lower() if ext else ""
  if b.startswith(b"%PDF-"):
   pdf=fitz.open(stream=b,filetype="pdf");texts=[p.get_text("text") for p in pdf]
   txt="\n".join(texts);rec.update({"format":"pdf","pages":len(texts),"text_chars":len(txt),"text_preview":txt[:2500],"extraction":"pymupdf"})
  elif b.startswith(b"PK\x03\x04"):
   with zipfile.ZipFile(io.BytesIO(b)) as z:
    names=z.namelist()
    if "word/document.xml" in names:
     root=ET.fromstring(z.read("word/document.xml"));txt=" ".join(x.text or "" for x in root.iter() if x.tag.endswith("}t"));rec.update({"format":"docx","text_chars":len(txt),"text_preview":txt[:2500],"extraction":"word-xml"})
    elif "xl/workbook.xml" in names:
     wb=openpyxl.load_workbook(io.BytesIO(b),read_only=True,data_only=True);parts=[]
     for ws in wb.worksheets:
      for row in ws.iter_rows(values_only=True):
       vals=[str(v) for v in row if v is not None]
       if vals:parts.append(" | ".join(vals))
     txt="\n".join(parts);rec.update({"format":"xlsx","text_chars":len(txt),"text_preview":txt[:2500],"extraction":"openpyxl"})
    elif "content.xml" in names:
     root=ET.fromstring(z.read("content.xml"));txt="\n".join("".join(p.itertext()).strip() for p in root.iter() if p.tag.endswith("}p") and "".join(p.itertext()).strip());rec.update({"format":"odt","text_chars":len(txt),"text_preview":txt[:2500],"extraction":"odt-xml"})
  elif b.startswith(bytes.fromhex("D0CF11E0A1B11AE1")):
   if ext=="xls":
    wb=xlrd.open_workbook(file_contents=b);parts=[]
    for ws in wb.sheets():
     for row in range(ws.nrows):
      vals=[str(v) for v in ws.row_values(row) if str(v).strip()]
      if vals:parts.append(" | ".join(vals))
    txt="\n".join(parts);rec.update({"format":"xls","text_chars":len(txt),"text_preview":txt[:2500],"extraction":"xlrd"})
   else:
    Path("/tmp/tuzina.doc").write_bytes(b);p=subprocess.run(["antiword","/tmp/tuzina.doc"],capture_output=True,text=True,timeout=30);txt=p.stdout;rec.update({"format":"doc","text_chars":len(txt),"text_preview":txt[:2500],"extraction":"antiword","returncode":p.returncode})
  elif ext=="rtf":
   txt=b.decode("latin-1",errors="replace")
   txt=re.sub(r"\\'[0-9a-fA-F]{2}"," ",txt);txt=re.sub(r"\\[a-zA-Z]+-?\d* ?"," ",txt);txt=re.sub(r"[{}]"," ",txt)
   rec.update({"format":"rtf","text_chars":len(txt),"text_preview":txt[:2500],"extraction":"basic-rtf-strip"})
  else:rec["format"]="unknown"
  altbase=norm(re.sub(r"\.(pdf|docx?|odt|xlsx?|xls|rtf)$","",d["title"],flags=re.I))
  matches=[{"file_id":fid,"official_filename":name} for fid,name,nm in orig if altbase and (altbase in nm or nm in altbase)]
  rec["official_form_matches"]=matches
 except Exception as e:rec["error"]=repr(e)
 results.append(rec)
 print(json.dumps({"n":n,"title":rec["title"],"status":rec.get("status"),"format":rec.get("format"),"bytes":rec.get("bytes"),"text_chars":rec.get("text_chars"),"matches":rec.get("official_form_matches"),"error":rec.get("error")},ensure_ascii=False),flush=True)
out={"checked_at":datetime.now(timezone.utc).isoformat(),"source_page":PAGE,"page_status":page.status_code,"page_bytes":len(page.content),"discovered_links":len(links),"unique_files":len(unique),"files_with_text":sum(1 for x in results if x.get("text_chars",0)>0),"matched_official_municipal_form_files":len(set(m["file_id"] for x in results for m in x.get("official_form_matches",[]))),"results":results}
Path("data/tuzina_forms_mirror_audit_2026-12-17.json").write_text(json.dumps(out,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")

# Trigger one-time public forms mirror audit.
