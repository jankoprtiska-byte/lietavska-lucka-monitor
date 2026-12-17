import json,subprocess,zipfile,io,os,xml.etree.ElementTree as ET
from datetime import datetime,timezone
from pathlib import Path
import requests,fitz,docx,openpyxl,xlrd

SAMPLES=[
 {"section":"Faktúry - dom kultúry","id":"534781","name":"Kniha_prijatych_faktur-1-12-2014.pdf","timestamp":"20220319222855","ext":"pdf"},
 {"section":"Tlačivá","id":"1166190","name":"ziadost_vjazd_na_pozemok.pdf","timestamp":"20231130143321","ext":"pdf"},
 {"section":"Tlačivá","id":"1166188","name":"ziadost_vjazd_na_pozemok.docx","timestamp":"20231130171837","ext":"docx"},
 {"section":"Tlačivá","id":"1166189","name":"ziadost_vjazd_na_pozemok.odt","timestamp":"20231130175635","ext":"odt"},
 {"section":"Projekty","id":"582706","name":"pozvanka_krstknihy.pdf","timestamp":"20220320052602","ext":"pdf"},
 {"section":"Stavebné formuláre","id":"2248236","name":"spravne_poplatky_od_15_03_do_31_03_2025.pdf","timestamp":"20250610191735","ext":"pdf"},
 {"section":"Stavebné formuláre","id":"2248255","name":"ziadost_preskumanie_sposobilosti_stavby_na_uzivanie.docx","timestamp":"20250610182832","ext":"docx"},
 {"section":"Stavebné formuláre","id":"2248256","name":"ziadost_preskumanie_sposobilosti_stavby_na_uzivanie.odt","timestamp":"20250610183700","ext":"odt"},
 {"section":"Úradná tabuľa","id":"2482633","name":"zverejnenie_zameru_nebusova.pdf","timestamp":"20261014215556","ext":"pdf"},
 {"section":"Podlimitné zákazky","id":"923829","name":"Vyzva_oznamenie_1234_-_wyp.pdf","timestamp":"20231130201017","ext":"pdf"},
 {"section":"Podlimitné zákazky","id":"923833","name":"Jednotny-europsky-dokument-JED.doc","timestamp":"20231130200438","ext":"doc"},
 {"section":"Podlimitné zákazky","id":"826770","name":"Priloha-c-41_Vykaz-vymer-stavebne-upravy.xls","timestamp":"20231130235316","ext":"xls"},
 {"section":"Podlimitné zákazky","id":"923841","name":"Priloha-c-45_Vykaz-vymer.xlsx","timestamp":"20231130232500","ext":"xlsx"},
 {"section":"Spravodaj obce","id":"1229517","name":"rocnik_17_cislo_2.pdf","timestamp":"20231130181815","ext":"pdf"}
]
s=requests.Session()
s.headers.update({"User-Agent":"Mozilla/5.0 (compatible; LietavskaLuckaMonitor/1.0)"})
results=[]
for d in SAMPLES:
 original=f"https://www.lietavskalucka.sk/download_file_f.php?id={d['id']}"
 url=f"https://web.archive.org/web/{d['timestamp']}id_/{original}"
 rec={**d,"url":url}
 try:
  attempts=[]
  candidates=[url,f"https://web.archive.org/web/{d['timestamp']}/{original}",f"http://web.archive.org/web/{d['timestamp']}id_/{original}"]
  r=None;b=b""
  for candidate in candidates:
   try:
    rr=s.get(candidate,timeout=90,allow_redirects=True)
    valid=((d["ext"]=="pdf" and rr.content.startswith(b"%PDF-")) or
           (d["ext"] in ("docx","xlsx","odt") and rr.content.startswith(b"PK\\x03\\x04")) or
           (d["ext"] in ("doc","xls") and rr.content.startswith(bytes.fromhex("D0CF11E0A1B11AE1"))))
    attempts.append({"url":candidate,"status":rr.status_code,"content_type":rr.headers.get("Content-Type",""),"bytes":len(rr.content),"signature_valid":valid})
    r=rr;b=rr.content
    if valid:break
   except Exception as e:attempts.append({"url":candidate,"error":repr(e)})
  rec["attempts"]=attempts
  rec.update({"status":r.status_code if r else None,"content_type":r.headers.get("Content-Type","") if r else None,"bytes":len(b),"final_url":r.url if r else None})
  rec["signature_valid"]=(
   (d["ext"]=="pdf" and b.startswith(b"%PDF-")) or
   (d["ext"] in ("docx","xlsx","odt") and b.startswith(b"PK\x03\x04")) or
   (d["ext"] in ("doc","xls") and b.startswith(bytes.fromhex("D0CF11E0A1B11AE1")))
  )
  if not rec["signature_valid"]:
   rec["error"]="Downloaded bytes do not match expected file signature."
  elif d["ext"]=="pdf":
   pdf=fitz.open(stream=b,filetype="pdf");texts=[p.get_text("text") for p in pdf]
   rec.update({"pages":len(texts),"text_chars":sum(len(x) for x in texts),"text_preview":"\n".join(texts)[:2000],"extraction":"pymupdf"})
  elif d["ext"]=="docx":
   doc=docx.Document(io.BytesIO(b));txt="\n".join(p.text for p in doc.paragraphs)
   for table in doc.tables:
    for row in table.rows:txt+="\n"+" | ".join(c.text for c in row.cells)
   rec.update({"text_chars":len(txt),"text_preview":txt[:2000],"extraction":"python-docx"})
  elif d["ext"]=="odt":
   with zipfile.ZipFile(io.BytesIO(b)) as z:
    root=ET.fromstring(z.read("content.xml"))
   ns={"text":"urn:oasis:names:tc:opendocument:xmlns:text:1.0"}
   paras=[]
   for node in root.findall(".//text:p",ns)+root.findall(".//text:h",ns):
    value="".join(node.itertext()).strip()
    if value:paras.append(value)
   txt="\\n".join(paras)
   rec.update({"text_chars":len(txt),"text_preview":txt[:2000],"extraction":"odt-content-xml"})
  elif d["ext"]=="xlsx":
   wb=openpyxl.load_workbook(io.BytesIO(b),read_only=True,data_only=True)
   parts=[]
   for ws in wb.worksheets:
    parts.append(f"[{ws.title}]")
    for row in ws.iter_rows(values_only=True):
     vals=[str(v) for v in row if v is not None]
     if vals:parts.append(" | ".join(vals))
   txt="\n".join(parts)
   rec.update({"sheets":wb.sheetnames,"text_chars":len(txt),"text_preview":txt[:2000],"extraction":"openpyxl"})
  elif d["ext"]=="xls":
   wb=xlrd.open_workbook(file_contents=b);parts=[]
   for ws in wb.sheets():
    parts.append(f"[{ws.name}]")
    for row in range(ws.nrows):
     vals=[str(v) for v in ws.row_values(row) if str(v).strip()]
     if vals:parts.append(" | ".join(vals))
   txt="\n".join(parts)
   rec.update({"sheets":wb.sheet_names(),"text_chars":len(txt),"text_preview":txt[:2000],"extraction":"xlrd"})
  elif d["ext"]=="doc":
   tmp="/tmp/sample.doc";Path(tmp).write_bytes(b)
   p=subprocess.run(["antiword",tmp],capture_output=True,text=True,timeout=30)
   txt=p.stdout
   rec.update({"text_chars":len(txt),"text_preview":txt[:2000],"extraction":"antiword","returncode":p.returncode})
 except Exception as e:rec["exception"]=repr(e)
 results.append(rec)
 print(json.dumps({"id":rec["id"],"ext":rec["ext"],"status":rec.get("status"),"signature":rec.get("signature_valid"),"text_chars":rec.get("text_chars"),"exception":rec.get("exception"),"error":rec.get("error")},ensure_ascii=False),flush=True)
out={"checked_at":datetime.now(timezone.utc).isoformat(),"samples_tested":len(results),"raw_downloads_success":sum(1 for x in results if x.get("signature_valid")),"text_extracted":sum(1 for x in results if x.get("text_chars",0)>0),"results":results}
Path("data/wayback_auxiliary_format_probe_2026-12-17.json").write_text(json.dumps(out,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")

# Trigger one-time multi-format archive extraction test.
