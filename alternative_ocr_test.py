import json
import time
from datetime import datetime, timezone
from pathlib import Path

import fitz
import numpy as np
import requests
from rapidocr import EngineType, ModelType, OCRVersion, RapidOCR

DOCUMENTS = [
    {
        "name": "cenova_ponuka.pdf",
        "url": "https://lietavskalucka.esmao.sk/download.dat?id=DCBA21BB3977462C968D7745B37EC1DB-42A06A04959F06623C2AA8FF1EE76341",
        "purpose": "Jednostranová cenová ponuka – krátky dokument s tabuľkovým/ponukovým obsahom.",
    },
    {
        "name": "SKM_C360i24050310570.pdf",
        "url": "https://lietavskalucka.esmao.sk/download.dat?id=76B15817CBD04B90A2A13E1F28B83BF7-84A647227DDCC1C7E085296FB791D3B5",
        "purpose": "Dvojstranový sken správneho/vyvlastňovacieho konania.",
    },
    {
        "name": "LC_Turie_Oznamenie.pdf",
        "url": "https://lietavskalucka.esmao.sk/download.dat?id=8F3F4D8C3AD7464787C5789301545B3C-A092420839724E253FAC716CF99C014D",
        "purpose": "Trojs stranové úradné oznámenie – viacstranový dokument.",
    },
    {
        "name": "verejna-vyhlaska-L-Lucka-pokracovanie-v-pracach.pdf",
        "url": "https://lietavskalucka.esmao.sk/download.dat?id=756929DEF55F4D089AB13054575993A0-4307DFF6CD927A40C8A14A4358FEAA16",
        "purpose": "Najnovšia verejná vyhláška z úradnej tabule z 16.12.2026; kontrola PDF s nekvalitne mapovanou textovou vrstvou.",
    },
]
OUT = Path("diagnostics/alternative_ocr_test.json")
OUT.parent.mkdir(exist_ok=True)


def main():
    print("Inicializujem RapidOCR (PP-OCRv6 small, slovenčina, ONNX Runtime).", flush=True)
    engine = RapidOCR(params={
        "Det.engine_type": EngineType.ONNXRUNTIME,
        "Det.lang_type": "sk",
        "Det.model_type": ModelType.SMALL,
        "Det.ocr_version": OCRVersion.PPOCRV6,
        "Rec.engine_type": EngineType.ONNXRUNTIME,
        "Rec.lang_type": "sk",
        "Rec.model_type": ModelType.SMALL,
        "Rec.ocr_version": OCRVersion.PPOCRV6,
    })

    documents = []
    for doc_index, item in enumerate(DOCUMENTS, start=1):
        print(f"\\n===== DOKUMENT {doc_index}/{len(DOCUMENTS)}: {item['name']} =====", flush=True)
        started_doc = time.time()
        response = requests.get(item["url"], timeout=(20, 120))
        response.raise_for_status()
        if not response.content.startswith(b"%PDF-"):
            raise RuntimeError(f"Zdroj {item['name']} nevrátil PDF súbor.")
        pdf = fitz.open(stream=response.content, filetype="pdf")
        print(f"PDF má {len(pdf)} strán ({len(response.content)} bajtov).", flush=True)

        pages = []
        for index, page in enumerate(pdf):
            started = time.time()
            pix = page.get_pixmap(dpi=180, colorspace=fitz.csRGB, alpha=False)
            image = np.frombuffer(pix.samples, dtype=np.uint8).reshape(pix.height, pix.width, 3)
            result = engine(image)
            lines = []
            if result is not None and getattr(result, "txts", None):
                boxes = getattr(result, "boxes", None)
                for i, text in enumerate(result.txts):
                    if not text or not text.strip():
                        continue
                    box = boxes[i] if boxes is not None and len(boxes) > i else None
                    y = float(np.mean(box[:, 1])) if box is not None else float(i)
                    x = float(np.mean(box[:, 0])) if box is not None else 0.0
                    score = float(result.scores[i]) if getattr(result, "scores", None) and len(result.scores) > i else None
                    lines.append({"x": x, "y": y, "text": text.strip(), "confidence": score})
            lines.sort(key=lambda line: (round(line["y"] / 12), line["x"]))
            page_text = "\\n".join(line["text"] for line in lines)
            pages.append({
                "page": index + 1,
                "chars": len(page_text),
                "lines": len(lines),
                "elapsed_seconds": round(time.time() - started, 2),
                "text": page_text,
                "lines_detail": lines,
            })
            print(f"Strana {index + 1}/{len(pdf)}: {len(lines)} riadkov, {len(page_text)} znakov, {pages[-1]['elapsed_seconds']} s", flush=True)

        full_text = "\\n\\n".join(f"--- STRANA {page['page']} ---\\n{page['text']}" for page in pages)
        documents.append({
            "source_filename": item["name"],
            "source_url": item["url"],
            "purpose": item["purpose"],
            "pdf_pages": len(pdf),
            "pages_with_text": sum(1 for page in pages if page["chars"] > 0),
            "total_chars": len(full_text),
            "elapsed_seconds": round(time.time() - started_doc, 2),
            "pages": pages,
            "full_text": full_text,
        })
        pdf.close()

        report = {
            "checked_at_utc": datetime.now(timezone.utc).isoformat(),
            "engine": "RapidOCR 3.x / PP-OCRv6 small / ONNX Runtime",
            "language": "sk",
            "documents_requested": len(DOCUMENTS),
            "documents_completed": len(documents),
            "documents": documents,
        }
        OUT.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"Dokončený dokument {item['name']}; priebežný report uložený.", flush=True)

    print("\\n===== SÚHRN OCR =====", flush=True)
    for doc in documents:
        print(f"{doc['source_filename']}: {doc['pages_with_text']}/{doc['pdf_pages']} strán s textom, {doc['total_chars']} znakov, {doc['elapsed_seconds']} s", flush=True)


if __name__ == "__main__":
    main()
