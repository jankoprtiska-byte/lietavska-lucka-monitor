import json
from datetime import datetime, timezone
from pathlib import Path
import time
import fitz
import numpy as np
import requests
from PIL import Image
from rapidocr import EngineType, ModelType, OCRVersion, RapidOCR

DOCS=[
 {"id":"1817571","name":"Štandardy kvality dodávky tepla 2022","timestamp":"20231130165611","original":"https://www.lietavskalucka.sk/download_file_f.php?id=1817571","category":"static_document"},
 {"id":"1160502","name":"Zásady odmeňovania poslancov obecného zastupiteľstva 2019","timestamp":"20190917085619","original":"https://www.lietavskalucka.sk/download_file_f.php?id=1160502","category":"static_document"},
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
engine=RapidOCR(params={
 "Det.engine_type":EngineType.ONNXRUNTIME,"Det.lang_type":"sk","Det.model_type":ModelType.SMALL,"Det.ocr_version":OCRVersion.PPOCRV6,
 "Rec.engine_type":EngineType.ONNXRUNTIME,"Rec.lang_type":"sk","Rec.model_type":ModelType.SMALL,"Rec.ocr_version":OCRVersion.PPOCRV6,
})

def ocr_page(page):
 pix=page.get_pixmap(dpi=180,colorspace=fitz.csRGB,alpha=False)
 image=np.frombuffer(pix.samples,dtype=np.uint8).reshape(pix.height,pix.width,3)
 h,w=image.shape[:2]
 scale=min(1.0,2600/max(h,w))
 if scale<1.0:
  image=np.asarray(Image.fromarray(image).resize((max(1,int(w*scale)),max(1,int(h*scale))),Image.Resampling.LANCZOS))
 result=engine(image)
 if result is None or not getattr(result,"txts",None): return ""
 return "\n".join(x.strip() for x in result.txts if x and x.strip())

def candidate_urls(d):
 base=f"https://web.archive.org/web/{d['timestamp']}"
 original=d["original"]
 no_www=original.replace("://www.","://")
 http=original.replace("https://","http://")
 return [
  base+"id_/"+original,
  base+"/"+original,
  base+"if_/"+original,
  base+"id_/"+no_www,
  base+"id_/"+http,
 ]

manifest={"checked_at":datetime.now(timezone.utc).isoformat(),"source":"Internet Archive Wayback Machine CDX snapshots","documents":[]}
for d in DOCS:
 rec={**d,"archive_attempts":[]}
 content=None
 for archive_url in candidate_urls(d):
  attempt={"url":archive_url}
  try:
   r=s.get(archive_url,timeout=90,allow_redirects=True)
   attempt.update({"status":r.status_code,"final_url":r.url,"content_type":r.headers.get("Content-Type",""),"bytes":len(r.content),"pdf_signature":r.content.startswith(b"%PDF")})
   if r.status_code==200 and r.content.startswith(b"%PDF"):
    content=r.content
    attempt["selected"]=True
    rec["selected_archive_url"]=archive_url
    rec["http_status"]=r.status_code
    rec["bytes"]=len(content)
    break
  except Exception as e:
   attempt["error"]=repr(e)
  rec["archive_attempts"].append(attempt)
  time.sleep(1)
 if content is None:
  rec["error"]="No PDF returned by any Wayback replay variant"
  manifest["documents"].append(rec)
  continue
 try:
  pdf=fitz.open(stream=content,filetype="pdf")
  pages=[];chunks=[]
  for n,page in enumerate(pdf,1):
   text=page.get_text("text") or ""
   used_ocr=False
   if len(text.strip())<20:
    try:
     text=ocr_page(page)
     used_ocr=True
    except Exception as e:
     text=f"[OCR ERROR: {type(e).__name__}: {e}]"
   pages.append({"page":n,"chars":len(text),"used_ocr":used_ocr,"needs_review":len(text.strip())<20})
   chunks.append(f"===== STRANA {n} =====\n{text}")
  text_file=OUT/f"{d['id']}.txt"
  text_file.write_text("\n\n".join(chunks),encoding="utf-8")
  rec.update({"pdf_pages":len(pdf),"pages":pages,"text_pages":sum(1 for p in pages if not p["used_ocr"]),"ocr_pages":sum(1 for p in pages if p["used_ocr"]),"pages_with_text":sum(1 for p in pages if not p["needs_review"]),"text_file":str(text_file),"status":"text_and_ocr_extracted"})
 except Exception as e:
  rec["error"]=f"{type(e).__name__}: {e}"
 manifest["documents"].append(rec)
Path("data/wayback_extractions_manifest.json").write_text(json.dumps(manifest,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
print(json.dumps([{"id":x["id"],"name":x["name"],"status":x.get("http_status"),"bytes":x.get("bytes"),"pages":x.get("pdf_pages"),"text_pages":x.get("text_pages"),"ocr_pages":x.get("ocr_pages"),"pages_with_text":x.get("pages_with_text"),"error":x.get("error")} for x in manifest["documents"]],ensure_ascii=False,indent=2))
