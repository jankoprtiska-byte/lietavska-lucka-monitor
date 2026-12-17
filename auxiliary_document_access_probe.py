import json
from datetime import datetime,timezone
from pathlib import Path
import requests

TARGETS=[
 {"section":"Tlačivá","file_id":"2257256","filename":"F01_Zavazne-stanovisko-10-.pdf"},
 {"section":"Podlimitné zákazky","file_id":"923829","filename":"Vyzva_oznamenie_1234_-_wyp.pdf"},
 {"section":"Spravodaj obce","file_id":"1229517","filename":"rocnik_17_cislo_2.pdf"},
 {"section":"Projekty","file_id":"582706","filename":"project_attachment"},
 {"section":"Úradná tabuľa","file_id":"2517054","filename":"verejna-vyhlaska-L-Lucka-pokracovanie-v-pracach.pdf"},
]
s=requests.Session()
s.headers.update({"User-Agent":"Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 Chrome/130 Safari/537.36","Accept":"application/pdf,application/octet-stream,*/*"})
results=[]
for t in TARGETS:
 url="https://www.lietavskalucka.sk/download_file_f.php?id="+t["file_id"]
 x={**t,"url":url}
 try:
  r=s.get(url,timeout=60,allow_redirects=True)
  ctype=r.headers.get("Content-Type","")
  body=r.content
  x.update({"status":r.status_code,"final_url":r.url,"content_type":ctype,"bytes":len(body),"pdf_magic":body[:5]==b"%PDF-","hcaptcha":("hcaptcha" in r.text[:20000].lower() or "/verify?redirect=" in r.url),"preview":r.text[:250] if "text" in ctype or "html" in ctype else None})
 except Exception as e:x["error"]=repr(e)
 results.append(x)
out={"checked_at":datetime.now(timezone.utc).isoformat(),"results":results,"conclusion":"Probe only; no document content is saved."}
Path("auxiliary_document_access_probe.json").write_text(json.dumps(out,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
print(json.dumps(results,ensure_ascii=False,indent=2))

# Trigger one-time access probe after workflow registration.
