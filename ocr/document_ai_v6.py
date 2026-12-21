import argparse
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

import pymupdf
import pytesseract
from PIL import Image

RULES = {
    "ANGKASA": ["BORANG PERMOHONAN KEANGGOTAAN", "NAMA PENUH KOPERASI",
                "JUMLAH SYER ANGGOTA", "JAWATANKUASA AUDIT DALAMAN",
                "KADAR BAYARAN FI MASUK", "PERAKUAN ANGKASA"],
    "PASSPORT": ["PASSPORT", "NATIONALITY", "DATE OF BIRTH",
                 "DATE OF EXPIRY", "GIVEN NAMES", "SURNAME"],
    "VISA": ["VISA NUMBER", "VISA TYPE", "VISA CATEGORY", "NUMBER OF ENTRIES",
             "VALID FROM", "VALID UNTIL", "DURATION OF STAY"],
    "IDENTITY_CARD": ["MYKAD", "KAD PENGENALAN"],
    "INVOICE": ["INVOICE", "INVOICE NUMBER", "AMOUNT DUE", "SUBTOTAL"],
}

def classify(text):
    text = " ".join(text.upper().split())
    scores = {k: sum(w in text for w in words) for k, words in RULES.items()}
    if scores["ANGKASA"] >= 2:
        kind = "ANGKASA"
    elif scores["VISA"] >= 2:
        kind = "VISA"
    elif scores["PASSPORT"] >= 3 and "PASSPORT" in text:
        kind = "PASSPORT"
    elif scores["IDENTITY_CARD"]:
        kind = "IDENTITY_CARD"
    elif scores["INVOICE"] >= 2:
        kind = "INVOICE"
    else:
        kind = "UNKNOWN"
    return kind, scores

def angkasa_page(text):
    text = " ".join(text.upper().split())
    groups = [RULES["ANGKASA"][i:i+2] for i in (0, 2, 4)]
    scores = [sum(w in text for w in group) for group in groups]
    return scores.index(2)+1 if scores.count(2)==1 and sum(scores)==2 else None

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("pdf", nargs="?", default="ANGKASA__Sample.pdf")
    ap.add_argument("--output", default="OCR_V6_1")
    ap.add_argument("--parser", default=str(Path(__file__).resolve().with_name("angkasa_ocr_v5.py")))
    args = ap.parse_args()
    source = Path(args.pdf).resolve()
    out = Path(args.output).resolve()
    out.mkdir(parents=True, exist_ok=True)
    if os.name == "nt" and not shutil.which("tesseract"):
        pytesseract.pytesseract.tesseract_cmd = r"C:\\Program Files\\Tesseract-OCR\\tesseract.exe"
    lang = "eng+msa" if "msa" in pytesseract.get_languages() else "eng"
    pages = []
    with pymupdf.open(source) as doc:
        if not len(doc) or doc.needs_pass:
            raise ValueError("Empty or encrypted PDF")
        for i, page in enumerate(doc, 1):
            print(f"Classifying page {i}...", flush=True)
            text = page.get_text("text")
            method = "EMBEDDED_TEXT"
            if len(text.strip()) < 100:
                pix = page.get_pixmap(dpi=300, colorspace=pymupdf.csRGB, alpha=False)
                image = Image.frombytes("RGB", (pix.width, pix.height), pix.samples)
                text = pytesseract.image_to_string(image, lang=lang, config="--psm 11", timeout=30)
                method = "OCR"
            kind, scores = classify(text)
            pages.append(dict(page=i, document_type=kind, extraction_method=method,
                              detection_scores=scores, text=text,
                              template_page=angkasa_page(text) if kind=="ANGKASA" else None))
    kinds = {p["document_type"] for p in pages}
    kind = next(iter(kinds)) if len(kinds)==1 else "MIXED"
    result = dict(filename=source.name, page_count=len(pages), pages=pages,
                  document_type=kind, requires_review=True,
                  status="RAW_TEXT_ONLY", structured_data=None, review_flags=[])
    ordered = [p["template_page"] for p in pages]
    if kind == "ANGKASA" and ordered == [1,2,3]:
        try:
            # Unique output directory prevents reuse of stale JSON.
            import uuid
            run = out / ("angkasa_" + uuid.uuid4().hex[:12])
            subprocess.run([sys.executable, str(Path(args.parser).resolve()),
                            str(source), "--output", str(run)], check=True, timeout=240)
            data = json.loads((run / "ANGKASA_Structured.json").read_text(encoding="utf-8"))
            if not all(k in data for k in "ABCDEFGH"):
                raise ValueError("V5 output does not contain all eight sections")
            result["structured_data"] = data
            result["structured_output_folder"] = str(run)
            result["status"] = "STRUCTURED_EXTRACTION_COMPLETED"
        except (OSError, ValueError, subprocess.CalledProcessError, subprocess.TimeoutExpired) as exc:
            result["status"] = "PARSER_ERROR"
            result["review_flags"].append(str(exc))
    elif "ANGKASA" in kinds:
        result["review_flags"].append("ANGKASA template pages incomplete, reordered, mixed or uncertain; fixed-coordinate parser not run.")
    else:
        result["review_flags"].append("Dedicated structured parser not implemented for this document type.")
    (out / "Document_Result.json").write_text(json.dumps(result, indent=2, ensure_ascii=False), encoding="utf-8")
    (out / "Extracted_Text.txt").write_text("\n".join(p["text"] for p in pages), encoding="utf-8")
    print(f"Document: {kind}; status: {result['status']}; output: {out}")

if __name__ == "__main__":
    main()
