import json,io,hashlib
from datetime import datetime,timezone
from pathlib import Path
import requests,docx

FILES=[
 {"form":"F01","file_id":"2350584","filename":"F01_Zavazne-stanovisko-10 (1).docx","official_ids":["2257255"]},
 {"form":"F02","file_id":"2350583","filename":"F02_Stavebny-zamer-10 (1).docx","official_ids":["2257258"]},
 {"form":"F03","file_id":"2350582","filename":"F03_Zmena-stavebneho-zameru-14.docx","official_ids":["2257261"]},
 {"form":"F04","file_id":"2350581","filename":"F04_Dolozka-suladu-10 (1).docx","official_ids":["2257263"]},
 {"form":"F05","file_id":"2350580","filename":"F05_Projekt-stavby-9.docx","official_ids":["2257265"]},
 {"form":"F06","file_id":"2350579","filename":"F06_Zmena-projektu-stavby-1.docx","official_ids":["2257267"]},
 {"form":"F10","file_id":"2350578","filename":"F10_Ina-ziadost_02-1 (1).docx","official_ids":["2257269"]},
 {"form":"F11","file_id":"2350577","filename":"F11_Ohlasenie-13 (2).docx","official_ids":["2257278"]},
 {"form":"F13","file_id":"2350576","filename":"F13_Vseobecny-formular-1 (1).docx","official_ids":["2257270"]}
]
s=requests.Session();s.headers.update({"User-Agent":"Mozilla/5.0 (compatible; LietavskaLuckaMonitor/1.0)"})
results=[]
for d in FILES:
 url=f"https://www.tuzina.sk/download_file_f.php?id={d['file_id']}"
 rec={**d,"url":url}
 try:
  r=s.get(url,timeout=90,allow_redirects=True);b=r.content
  rec.update({"status":r.status_code,"final_url":r.url,"content_type":r.headers.get("Content-Type",""),"bytes":len(b),"sha256":hashlib.sha256(b).hexdigest(),"docx_signature":b.startswith(b"PK\x03\x04")})
  if rec["docx_signature"]:
   doc=docx.Document(io.BytesIO(b));txt="\n".join(p.text for p in doc.paragraphs)
   for table in doc.tables:
    for row in table.rows:txt+="\n"+" | ".join(c.text for c in row.cells)
   rec.update({"text_chars":len(txt),"text_preview":txt[:2500],"extraction":"python-docx"})
  else:rec["preview"]=r.text[:300] if "text" in r.headers.get("Content-Type","") else b[:50].hex()
 except Exception as e:rec["error"]=repr(e)
 results.append(rec)
 print(json.dumps({"form":rec["form"],"status":rec.get("status"),"bytes":rec.get("bytes"),"signature":rec.get("docx_signature"),"text_chars":rec.get("text_chars"),"error":rec.get("error")},ensure_ascii=False),flush=True)
out={"checked_at":datetime.now(timezone.utc).isoformat(),"source_page":"https://www.tuzina.sk/stavebny-urad.html","files_tested":len(results),"downloaded_docx":sum(1 for x in results if x.get("docx_signature")),"text_extracted":sum(1 for x in results if x.get("text_chars",0)>0),"results":results}
Path("data/tuzina_forms_direct_download_probe_2026-12-17.json").write_text(json.dumps(out,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
