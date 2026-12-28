"""Export routes for JSON, XLSX, and PDF formulation reports."""

import io
import json
import textwrap

import pandas as pd
from fastapi import APIRouter
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
from reportlab.lib.pagesizes import LETTER
from reportlab.pdfgen import canvas

from app.core.config import settings

router = APIRouter(prefix="/exports", tags=["exports"])


class ExportPayload(BaseModel):
    evaluation: dict


@router.post("/json")
async def export_json(payload: ExportPayload) -> StreamingResponse:
    """Export full evaluation JSON with persistent research disclaimer."""
    doc = {"disclaimer": settings.research_disclaimer, "evaluation": payload.evaluation}
    raw = json.dumps(doc, indent=2).encode("utf-8")
    return StreamingResponse(
        io.BytesIO(raw),
        media_type="application/json",
        headers={"Content-Disposition": "attachment; filename=formulalab-report.json"},
    )


@router.post("/xlsx")
async def export_xlsx(payload: ExportPayload) -> StreamingResponse:
    """Export batch formula and cost breakdown as an Excel workbook."""
    ev = payload.evaluation
    mb = ev.get("mass_balance", {})
    items = mb.get("items_per_batch", [])
    df_formula = pd.DataFrame(items)
    df_meta = pd.DataFrame(
        [
            {"key": "Disclaimer", "value": settings.research_disclaimer},
            {"key": "Feasible", "value": str(ev.get("feasible"))},
            {"key": "Overall Score", "value": str(ev.get("overall_score"))},
            {"key": "INCI Declaration", "value": ", ".join(mb.get("inci_declaration", []))},
        ]
    )

    buf = io.BytesIO()
    with pd.ExcelWriter(buf, engine="openpyxl") as writer:
        df_meta.to_excel(writer, sheet_name="Summary", index=False)
        df_formula.to_excel(writer, sheet_name="Formula_Batch", index=False)
    buf.seek(0)

    return StreamingResponse(
        buf,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": "attachment; filename=formulalab-report.xlsx"},
    )


@router.post("/pdf")
async def export_pdf(payload: ExportPayload) -> StreamingResponse:
    """Export a clean PDF formulation report with disclaimer and INCI declaration."""
    ev = payload.evaluation
    mb = ev.get("mass_balance", {})
    items = mb.get("items_per_batch", [])

    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=LETTER)
    y = 750
    c.setFont("Helvetica-Bold", 14)
    c.drawString(50, y, "FormulaLab — Formulation Research Report")
    y -= 20

    c.setFont("Helvetica-Oblique", 8)
    for line in textwrap.wrap(settings.research_disclaimer, width=105):
        c.drawString(50, y, line)
        y -= 12
    y -= 12

    c.setFont("Helvetica-Bold", 10)
    c.drawString(50, y, f"Feasible: {ev.get('feasible')}   |   Score: {ev.get('overall_score')}/100")
    y -= 20

    c.setFont("Helvetica-Bold", 10)
    c.drawString(50, y, "Batch Formula:")
    y -= 16
    c.setFont("Helvetica", 9)
    for row in items:
        line = f"[{row.get('phase')}] {row.get('inci_name')} ({row.get('functional_role')}): {row.get('pct_ww')}%  |  {row.get('grams_per_batch')} g"
        c.drawString(60, y, line[:105])
        y -= 14
        if y < 60:
            c.showPage()
            c.setFont("Helvetica", 9)
            y = 750

    y -= 10
    if y < 80:
        c.showPage()
        y = 750
    c.setFont("Helvetica-Bold", 9)
    c.drawString(50, y, "INCI Declaration:")
    y -= 14
    c.setFont("Helvetica", 8)
    for line in textwrap.wrap(", ".join(mb.get("inci_declaration", [])), width=105):
        c.drawString(50, y, line)
        y -= 11
        if y < 50:
            c.showPage()
            c.setFont("Helvetica", 8)
            y = 750

    c.save()
    buf.seek(0)
    return StreamingResponse(
        buf,
        media_type="application/pdf",
        headers={"Content-Disposition": "attachment; filename=formulalab-report.pdf"},
    )
