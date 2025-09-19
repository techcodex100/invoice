import os
import re
import tempfile
from typing import Dict, Any, List

import pdfplumber
from fastapi import FastAPI, File, UploadFile, HTTPException
from fastapi.responses import JSONResponse

app = FastAPI(title="Invoice Cum Packing List Extractor API")


def extract_text_lines(path: str) -> List[str]:
    """Extract PDF text line by line"""
    lines = []
    with pdfplumber.open(path) as pdf:
        for page in pdf.pages:
            text = page.extract_text()
            if text:
                lines.extend(text.splitlines())
    return [l.strip() for l in lines if l.strip()]


def clean_cell(cell):
    return cell.strip() if cell else ""


def extract_line_items(path: str) -> List[Dict[str, Any]]:
    """Extract line items table"""
    items = []
    with pdfplumber.open(path) as pdf:
        for page in pdf.pages:
            tables = page.extract_tables()
            for table in tables:
                for row in table:
                    if row and row[0] and row[0].strip().isdigit():
                        items.append({
                            "sr_no": clean_cell(row[0]),
                            "description": clean_cell(row[1]) if len(row) > 1 else "",
                            "units": clean_cell(row[2]) if len(row) > 2 else "",
                            "rate": clean_cell(row[3]) if len(row) > 3 else "",
                            "amount": clean_cell(row[4]) if len(row) > 4 else ""
                        })
    return items


def extract_fields(path: str) -> Dict[str, Any]:
    lines = extract_text_lines(path)
    data: Dict[str, Any] = {}

    for i, line in enumerate(lines):
        if line.startswith("Invoice No."):
            data["invoice_no"] = lines[i + 1] if i + 1 < len(lines) else ""
        if line.startswith("I.E. Code No."):
            data["ie_code"] = lines[i + 1] if i + 1 < len(lines) else ""
        if "Buyer's Order No." in line:
            data["buyers_order_no"] = lines[i + 1] if i + 1 < len(lines) else ""
        if "Notify Party" in line:
            data["notify_party"] = lines[i + 1] if i + 1 < len(lines) else ""
        if "Country of Origin" in line:
            data["country_of_origin"] = lines[i + 1] if i + 1 < len(lines) else ""
        if "Country of Final Destination" in line:
            data["country_of_destination"] = lines[i + 1] if i + 1 < len(lines) else ""
        if line.startswith("Exporter"):
            data["exporter"] = lines[i + 1] if i + 1 < len(lines) else ""
        if line.startswith("Consignee"):
            data["consignee"] = lines[i + 1] if i + 1 < len(lines) else ""
        if line.startswith("Pre-Carriage By"):
            data["pre_carriage"] = lines[i + 1] if i + 1 < len(lines) else ""
        if line.startswith("Vessel"):
            data["vessel_voyage"] = lines[i + 1] if i + 1 < len(lines) else ""
        if line.startswith("Place of receipt"):
            data["place_of_receipt"] = lines[i + 1] if i + 1 < len(lines) else ""
        if "Port of Loading" in line:
            data["port_of_loading"] = lines[i + 1] if i + 1 < len(lines) else ""
        if "Port of Discharge" in line:
            data["port_of_discharge"] = lines[i + 1] if i + 1 < len(lines) else ""
        if "Final Destination" in line:
            data["final_destination"] = lines[i + 1] if i + 1 < len(lines) else ""
        if "Terms of Payment" in line:
            data["terms_of_payment"] = lines[i + 1] if i + 1 < len(lines) else ""
        if line.startswith("Total:"):
            data["total"] = line.split(":")[-1].strip()
        if "Amount Chargeable" in line:
            data["amount_chargeable"] = lines[i + 1] if i + 1 < len(lines) else ""
        if line.startswith("BIN NO:"):
            data["bin_no"] = line.split(":")[-1].strip()
        if "Drawback Sr. No." in line:
            data["drawback_sr_no"] = lines[i + 1] if i + 1 < len(lines) else ""
        if "Benefits under MEMS" in line:
            data["benefits_mems"] = lines[i + 1] if i + 1 < len(lines) else ""
        if "Shipment under ALQ" in line:
            data["shipment_alq"] = lines[i + 1] if i + 1 < len(lines) else ""
        if "DECLARATION" in line:
            decl_lines = [line]
            j = i + 1
            while j < len(lines) and "Authorised Signatory" not in lines[j]:
                decl_lines.append(lines[j])
                j += 1
            data["declaration"] = " ".join(decl_lines)

    # Authorised signature
    data["authorised_signature"] = "Yes" if any("Authorised Signatory" in l for l in lines) else ""

    # Line items
    data["line_items"] = extract_line_items(path)

    return data


@app.post("/extract_invoice")
async def extract_invoice(file: UploadFile = File(...)):
    if not file.filename.lower().endswith(".pdf"):
        raise HTTPException(status_code=400, detail="Only PDF files supported")

    with tempfile.NamedTemporaryFile(delete=False, suffix=".pdf") as tmp:
        tmp_path = tmp.name
        tmp.write(await file.read())

    try:
        data = extract_fields(tmp_path)
        return JSONResponse(content={"success": True, "fields": data})
    finally:
        os.unlink(tmp_path)


@app.get("/")
def root():
    return {"info": "Upload an Invoice Cum Packing List PDF at /extract_invoice"}
