import json
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import quote
import fitz
import requests

DOCS=[
 {"id":"1763889","name":"Štandardy kvality dodávky tepla 2021","timestamp":"20231201022653","original":"https://www.lietavskalucka.sk/download_file_f.php?id=1763889","category":"static_document"},
 {"id":"1903166","name":"Príloha č. 6 k Všeobecným podmienkam Domu kultúry","timestamp":"20231130134951","original":"https://www.lietavskalucka.sk/download_file_f.php?id=1903166","category":"static_document"},
 {"id":"1712341","name":"Smernica o oznamovaní protispoločenskej činnosti","timestamp":"20231130141639","original":"https://www.lietavskalucka.sk/download_file_f.php?id=1712341","category":"static_document"},
 {"id":"2359093","name":"Pozvánka na zasadnutie OZ 09.02.2026","timestamp":"20260204140857","original":"https://www.lietavskalucka.sk/download_file_f.php?id=2359093","category":"council"},
 {"id":"2388985","name":"Pozvánka na zasadnutie OZ 13.04.2026","timestamp":"20260409074556","original":"https://www.lietavskalucka.sk/download_file_f.php?id=2388985","category":"council"},
 {"id":"2395320","name":"Pozvánka na zasadnutie OZ 27.04.2026","timestamp":"20260421225615","original":"https://www.lietavskalucka.sk/download_file_f.php?id=2395320","category":"council"},
]
OUT=Path("data/wayback_extractions")
OUT.mkdir(parents=True,exist_ok=True)
s=requests.Session()
s.headers.update({"User-Agent":"Mozilla/5.0 (compatible; LietavskaLuckaMonitor/1.0)"})
manifest={"checked_at":datetime.now(timezone.utc).isoformat(),"source":"Internet Archive Wayback Machine CDX snapshots","documents":[]}
for d in DOCS:
 archive_url=f"https://web.archive.org/web/{d['timestamp']}id_/{d['original']}"
 rec={**d,"archive_url":archive_url}
 try:
  r=s.get(archive_url,timeout=90,allow_redirects=True)
  rec.update({"http_status":r.status_code,"final_url":r.url,"content_type":r.headers.get("Content-Type",""),"bytes":len(r.content),"pdf_signature":r.content.startswith(b"%PDF")})
  if r.status_code==200 and r.content.startswith(b"%PDF"):
   pdf=fitz.open(stream=r.content,filetype="pdf")
   pages=[]
   chunks=[]
   for n,page in enumerate(pdf,1):
    text=page.get_text("text") or ""
    pages.append({"page":n,"chars":len(text),"needs_ocr":len(text.strip())<20})
    chunks.append(f"===== STRANA {n} =====\n{text}")
   text_file=OUT/f"{d['id']}.txt"
   text_file.write_text("\n\n".join(chunks),encoding="utf-8")
   rec.update({"pdf_pages":len(pdf),"pages":pages,"text_pages":sum(1 for p in pages if not p["needs_ocr"]),"ocr_pages":sum(1 for p in pages if p["needs_ocr"]),"text_file":str(text_file)})
  else:
   rec["error"]="Archive response was not a PDF"
 except Exception as e:
  rec["error"]=repr(e)
 manifest["documents"].append(rec)
Path("data/wayback_extractions_manifest.json").write_text(json.dumps(manifest,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
print(json.dumps([{"id":x["id"],"name":x["name"],"status":x.get("http_status"),"pdf":x.get("pdf_signature"),"bytes":x.get("bytes"),"pages":x.get("pdf_pages"),"text_pages":x.get("text_pages"),"ocr_pages":x.get("ocr_pages"),"error":x.get("error")} for x in manifest["documents"]],ensure_ascii=False,indent=2))
