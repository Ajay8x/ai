"""
AJAX AI - Universal Document Creator Plugin (Jarvis-inspired)
Generates PDF, Word (.docx), Excel (.xlsx), PowerPoint (.pptx), TXT, Markdown, CSV, JSON, and HTML files locally
with direct browser download URLs.
"""

import base64
import html
import json
import os
import re
import tempfile
from datetime import datetime
from typing import List, Optional, Tuple
from plugins.base import BasePlugin
from tools.base import BaseTool, ToolResult
from core.permissions import PermissionLevel, ToolCategory

OUT_DIR = (
    os.path.join(tempfile.gettempdir(), "ajax_generated_docs")
    if os.environ.get("VERCEL")
    else os.path.join("data", "generated_docs")
)
SUPPORTED_FORMATS = {"pdf", "docx", "xlsx", "pptx", "txt", "md", "csv", "json", "html"}


def _register_pdf_fonts() -> Tuple[str, str, str, bool]:
    """Register Unicode/Hindi-capable fonts when available; return (regular, bold, mono, unicode_ok)."""
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.ttfonts import TTFont

    regular, bold, mono, unicode_ok = "Helvetica", "Helvetica-Bold", "Courier", False

    # 1. Try Windows Nirmala UI (supports Latin + Devanagari/Hindi)
    nirmala_path = r"C:\Windows\Fonts\Nirmala.ttc"
    mangal_reg = r"C:\Windows\Fonts\mangal.ttf"
    mangal_bold = r"C:\Windows\Fonts\mangalb.ttf"
    linux_dejavu = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
    linux_dejavu_bold = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"

    try:
        if os.path.exists(nirmala_path):
            if "AjaxSans" not in pdfmetrics.getRegisteredFontNames():
                pdfmetrics.registerFont(TTFont("AjaxSans", nirmala_path, subfontIndex=0))
            if "AjaxSansBold" not in pdfmetrics.getRegisteredFontNames():
                pdfmetrics.registerFont(TTFont("AjaxSansBold", nirmala_path, subfontIndex=1))
            regular, bold, unicode_ok = "AjaxSans", "AjaxSansBold", True
        elif os.path.exists(mangal_reg):
            if "AjaxSans" not in pdfmetrics.getRegisteredFontNames():
                pdfmetrics.registerFont(TTFont("AjaxSans", mangal_reg))
            if os.path.exists(mangal_bold) and "AjaxSansBold" not in pdfmetrics.getRegisteredFontNames():
                pdfmetrics.registerFont(TTFont("AjaxSansBold", mangal_bold))
                bold = "AjaxSansBold"
            else:
                bold = "AjaxSans"
            regular, unicode_ok = "AjaxSans", True
        elif os.path.exists(linux_dejavu):
            if "AjaxSans" not in pdfmetrics.getRegisteredFontNames():
                pdfmetrics.registerFont(TTFont("AjaxSans", linux_dejavu))
            if os.path.exists(linux_dejavu_bold) and "AjaxSansBold" not in pdfmetrics.getRegisteredFontNames():
                pdfmetrics.registerFont(TTFont("AjaxSansBold", linux_dejavu_bold))
                bold = "AjaxSansBold"
            else:
                bold = "AjaxSans"
            regular, unicode_ok = "AjaxSans", True
    except Exception:
        regular, bold, unicode_ok = "Helvetica", "Helvetica-Bold", False

    consola_path = r"C:\Windows\Fonts\consola.ttf"
    try:
        if os.path.exists(consola_path):
            if "AjaxMono" not in pdfmetrics.getRegisteredFontNames():
                pdfmetrics.registerFont(TTFont("AjaxMono", consola_path))
            mono = "AjaxMono"
    except Exception:
        mono = "Courier"

    return regular, bold, mono, unicode_ok


def _clean_pdf_text(text: str, unicode_ok: bool) -> str:
    repl = {
        "①": "1.",
        "②": "2.",
        "③": "3.",
        "④": "4.",
        "⑤": "5.",
        "⚡": "*",
        "🏗️": "",
        "🔍": "",
        "💡": "",
        "✅": "[OK]",
        "❌": "[X]",
        "⬇": "",
        "•": "-",
    }
    out = str(text or "")
    for k, v in repl.items():
        out = out.replace(k, v)
    if not unicode_ok:
        out = out.replace("—", "-").replace("–", "-")
        out = out.encode("latin-1", "ignore").decode("latin-1")
    return out


def _md_inline_to_rl(text: str, bold_font: str, mono_font: str) -> str:
    escaped = html.escape(text, quote=False)
    # Inline code first
    escaped = re.sub(
        r"`([^`]+)`",
        lambda m: f'<font name="{mono_font}" backColor="#F1F5F9"> {m.group(1)} </font>',
        escaped,
    )
    # Bold **text**
    escaped = re.sub(
        r"\*\*([^*]+)\*\*",
        lambda m: f'<font name="{bold_font}"><b>{m.group(1)}</b></font>',
        escaped,
    )
    # Italic *text*
    escaped = re.sub(r"(?<!\*)\*([^*]+)\*(?!\*)", r"<i>\1</i>", escaped)
    return escaped


def _make_paragraph(text: str, style, bold_font: str, mono_font: str, raw: bool = False):
    from reportlab.platypus import Paragraph

    markup = html.escape(text, quote=False) if raw else _md_inline_to_rl(text, bold_font, mono_font)
    try:
        return Paragraph(markup, style)
    except Exception:
        return Paragraph(html.escape(text, quote=False), style)


def _render_styled_pdf(out_path: str, title: str, body_text: str) -> None:
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import letter
    from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
    from reportlab.lib.units import inch
    from reportlab.platypus import HRFlowable, Paragraph, Preformatted, SimpleDocTemplate, Spacer, Table, TableStyle

    regular, bold, mono, unicode_ok = _register_pdf_fonts()
    clean_title = _clean_pdf_text(title, unicode_ok).strip() or "AJAX AI Document"
    clean_body = _clean_pdf_text(body_text, unicode_ok)

    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        "AjaxTitle",
        parent=styles["Title"],
        fontName=bold,
        fontSize=20,
        leading=25,
        textColor=colors.HexColor("#0F172A"),
        spaceAfter=4,
        alignment=0,
    )
    meta_style = ParagraphStyle(
        "AjaxMeta",
        parent=styles["Normal"],
        fontName=regular,
        fontSize=9,
        leading=12,
        textColor=colors.HexColor("#64748B"),
        spaceAfter=10,
    )
    h1_style = ParagraphStyle(
        "AjaxH1",
        parent=styles["Heading1"],
        fontName=bold,
        fontSize=14,
        leading=18,
        textColor=colors.HexColor("#1E3A8A"),
        spaceBefore=12,
        spaceAfter=5,
        keepWithNext=True,
    )
    h2_style = ParagraphStyle(
        "AjaxH2",
        parent=styles["Heading2"],
        fontName=bold,
        fontSize=12,
        leading=16,
        textColor=colors.HexColor("#0F172A"),
        spaceBefore=9,
        spaceAfter=4,
        keepWithNext=True,
    )
    body_style = ParagraphStyle(
        "AjaxBody",
        parent=styles["Normal"],
        fontName=regular,
        fontSize=10.5,
        leading=15,
        textColor=colors.HexColor("#1E293B"),
        spaceAfter=5,
    )
    bullet_style = ParagraphStyle(
        "AjaxBullet",
        parent=body_style,
        leftIndent=16,
        firstLineIndent=-10,
        spaceAfter=3,
    )
    code_style = ParagraphStyle(
        "AjaxCode",
        parent=styles["Code"],
        fontName=mono,
        fontSize=8.8,
        leading=12,
        textColor=colors.HexColor("#0F172A"),
        backColor=colors.HexColor("#F1F5F9"),
        leftIndent=8,
        rightIndent=8,
        spaceBefore=4,
        spaceAfter=6,
    )
    th_style = ParagraphStyle(
        "AjaxTH",
        parent=body_style,
        fontName=bold,
        fontSize=9.5,
        leading=13,
        textColor=colors.white,
        spaceAfter=0,
    )
    td_style = ParagraphStyle(
        "AjaxTD",
        parent=body_style,
        fontName=regular,
        fontSize=9.2,
        leading=13,
        spaceAfter=0,
    )

    story = [
        _make_paragraph(clean_title, title_style, bold, mono, raw=True),
        Paragraph(f"Generated by AJAX AI  |  {datetime.now().strftime('%Y-%m-%d %H:%M')}", meta_style),
        HRFlowable(width="100%", thickness=1.5, color=colors.HexColor("#2563EB"), spaceAfter=12),
    ]

    lines = clean_body.splitlines()
    i = 0
    n = len(lines)
    while i < n:
        line = lines[i]
        stripped = line.strip()

        # Blank line
        if not stripped:
            story.append(Spacer(1, 4))
            i += 1
            continue

        # Fenced code block
        if stripped.startswith("```"):
            code_lines = []
            i += 1
            while i < n and not lines[i].strip().startswith("```"):
                code_lines.append(lines[i])
                i += 1
            i += 1
            code_block = "\n".join(code_lines) or " "
            story.append(Preformatted(code_block, code_style, maxLineLength=92))
            story.append(Spacer(1, 4))
            continue

        # Markdown table block
        if stripped.startswith("|") and "|" in stripped[1:]:
            table_rows = []
            while i < n and lines[i].strip().startswith("|"):
                row_txt = lines[i].strip().strip("|")
                cells = [c.strip() for c in row_txt.split("|")]
                # Skip separator row like ---|---
                if not all(re.fullmatch(r":?-{2,}:?", c or "---") for c in cells):
                    table_rows.append(cells)
                i += 1
            if table_rows:
                col_count = max(len(r) for r in table_rows)
                norm_rows = []
                for r_idx, r in enumerate(table_rows):
                    padded = r + [""] * (col_count - len(r))
                    cell_style = th_style if r_idx == 0 else td_style
                    norm_rows.append([_make_paragraph(c, cell_style, bold, mono) for c in padded])
                avail_w = letter[0] - 1.3 * inch
                col_widths = [avail_w / col_count] * col_count
                tbl = Table(norm_rows, colWidths=col_widths, repeatRows=1)
                tbl.setStyle(
                    TableStyle(
                        [
                            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1E293B")),
                            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F8FAFC")]),
                            ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#CBD5E1")),
                            ("VALIGN", (0, 0), (-1, -1), "TOP"),
                            ("TOPPADDING", (0, 0), (-1, -1), 5),
                            ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
                            ("LEFTPADDING", (0, 0), (-1, -1), 6),
                            ("RIGHTPADDING", (0, 0), (-1, -1), 6),
                        ]
                    )
                )
                story.append(Spacer(1, 4))
                story.append(tbl)
                story.append(Spacer(1, 8))
            continue

        # Horizontal rule
        if re.fullmatch(r"[-=*_]{3,}", stripped):
            story.append(HRFlowable(width="100%", thickness=0.75, color=colors.HexColor("#CBD5E1"), spaceBefore=4, spaceAfter=6))
            i += 1
            continue

        # Underline heading (next line is === or ---)
        if i + 1 < n and re.fullmatch(r"[=-]{3,}", lines[i + 1].strip()):
            style_to_use = h1_style if "=" in lines[i + 1] else h2_style
            story.append(_make_paragraph(stripped, style_to_use, bold, mono))
            i += 2
            continue

        # Markdown headings
        if stripped.startswith("### "):
            story.append(_make_paragraph(stripped[4:].strip(), h2_style, bold, mono))
            i += 1
            continue
        if stripped.startswith("## "):
            story.append(_make_paragraph(stripped[3:].strip(), h1_style, bold, mono))
            i += 1
            continue
        if stripped.startswith("# "):
            story.append(_make_paragraph(stripped[2:].strip(), h1_style, bold, mono))
            i += 1
            continue

        # Bullet or numbered list
        bullet_match = re.match(r"^[-*]\s+(.*)$", stripped)
        num_match = re.match(r"^(\d+[.)])\s+(.*)$", stripped)
        if bullet_match:
            story.append(_make_paragraph(f"-  {bullet_match.group(1)}", bullet_style, bold, mono))
            i += 1
            continue
        if num_match:
            story.append(_make_paragraph(f"{num_match.group(1)} {num_match.group(2)}", bullet_style, bold, mono))
            i += 1
            continue

        # Normal paragraph
        story.append(_make_paragraph(stripped, body_style, bold, mono))
        i += 1

    def _draw_chrome(canvas_obj, doc_obj):
        canvas_obj.saveState()
        canvas_obj.setFont(regular, 8.5)
        canvas_obj.setFillColor(colors.HexColor("#64748B"))
        canvas_obj.drawString(0.65 * inch, 0.42 * inch, "AJAX AI  |  Generated Document")
        canvas_obj.drawRightString(letter[0] - 0.65 * inch, 0.42 * inch, f"Page {doc_obj.page}")
        canvas_obj.restoreState()

    doc = SimpleDocTemplate(
        out_path,
        pagesize=letter,
        leftMargin=0.65 * inch,
        rightMargin=0.65 * inch,
        topMargin=0.65 * inch,
        bottomMargin=0.68 * inch,
        title=clean_title,
        author="AJAX AI",
    )
    doc.build(story, onFirstPage=_draw_chrome, onLaterPages=_draw_chrome)


def _safe_filename(name: str, ext: str) -> str:
    stem = re.sub(r"[^A-Za-z0-9._-]+", "_", (name or "document").strip()).strip("._") or "document"
    if not stem.lower().endswith(f".{ext}"):
        stem = f"{stem}.{ext}"
    return stem


class CreateDocumentTool(BaseTool):
    name = "create_document"
    description = (
        "Create a downloadable local document in any format: "
        "pdf, docx (Word), xlsx (Excel), pptx (PowerPoint), txt, md, csv, json, or html."
    )
    category = ToolCategory.CUSTOM
    permission = PermissionLevel.SAFE
    parameters_schema = {
        "type": "object",
        "properties": {
            "doc_type": {
                "type": "string",
                "enum": sorted(SUPPORTED_FORMATS),
                "description": "Output format (pdf, docx, xlsx, pptx, txt, md, csv, json, html)",
            },
            "title": {"type": "string", "description": "Document title"},
            "content": {"type": "string", "description": "Body text, JSON, HTML, or comma-separated rows for xlsx/csv"},
            "filename": {"type": "string", "description": "Optional filename"},
        },
        "required": ["doc_type", "title", "content"],
    }

    def execute(
        self,
        doc_type: str,
        title: str,
        content: str,
        filename: Optional[str] = None,
        **kwargs,
    ) -> ToolResult:
        fmt = (doc_type or "pdf").strip().lower().lstrip(".")
        if fmt not in SUPPORTED_FORMATS:
            return ToolResult(
                success=False,
                output=None,
                error=f"Unsupported doc_type '{fmt}'. Supported: {', '.join(sorted(SUPPORTED_FORMATS))}.",
            )

        os.makedirs(OUT_DIR, exist_ok=True)
        fname = _safe_filename(filename or f"{title}_{datetime.now().strftime('%Y%m%d_%H%M%S')}", fmt)
        out_path = os.path.abspath(os.path.join(OUT_DIR, fname))

        try:
            body_text = str(content or "")
            if fmt == "docx":
                from docx import Document
                doc = Document()
                doc.add_heading(title, level=1)
                for para in body_text.splitlines():
                    if para.strip():
                        doc.add_paragraph(para.strip())
                doc.save(out_path)
            elif fmt == "xlsx":
                from openpyxl import Workbook
                wb = Workbook()
                ws = wb.active
                ws.title = (title or "Sheet1")[:31]
                for row_str in body_text.splitlines():
                    if row_str.strip():
                        ws.append([c.strip() for c in row_str.split(",")])
                wb.save(out_path)
            elif fmt == "pptx":
                from pptx import Presentation
                prs = Presentation()
                title_slide = prs.slides.add_slide(prs.slide_layouts[0])
                title_slide.shapes.title.text = title
                if len(title_slide.placeholders) > 1:
                    title_slide.placeholders[1].text = f"Generated by AJAX AI ({datetime.now().strftime('%Y-%m-%d')})"
                blocks = [b.strip() for b in body_text.split("\n\n") if b.strip()] or [body_text]
                for idx, block in enumerate(blocks[:15], 1):
                    slide = prs.slides.add_slide(prs.slide_layouts[1])
                    lines = [ln.strip() for ln in block.splitlines() if ln.strip()]
                    slide.shapes.title.text = lines[0][:80] if lines else f"Slide {idx}"
                    body_lines = lines[1:] if len(lines) > 1 else lines
                    slide.placeholders[1].text = "\n".join(body_lines)
                prs.save(out_path)
            elif fmt == "pdf":
                _render_styled_pdf(out_path, title, body_text)
            elif fmt == "json":
                try:
                    parsed = json.loads(body_text)
                except Exception:
                    parsed = {"title": title, "generated_at": datetime.now().isoformat(), "content": body_text}
                with open(out_path, "w", encoding="utf-8") as f:
                    json.dump(parsed, f, indent=2, ensure_ascii=False)
            elif fmt == "html":
                html_doc = body_text if "<html" in body_text.lower() else (
                    f"<!DOCTYPE html><html><head><meta charset='utf-8'><title>{title}</title>"
                    "<style>body{font-family:system-ui,sans-serif;max-width:800px;margin:40px auto;padding:0 20px;line-height:1.6}</style>"
                    f"</head><body><h1>{title}</h1><div>{body_text.replace(chr(10), '<br>')}</div></body></html>"
                )
                with open(out_path, "w", encoding="utf-8") as f:
                    f.write(html_doc)
            elif fmt == "md":
                with open(out_path, "w", encoding="utf-8") as f:
                    f.write(f"# {title}\n\n{body_text}\n")
            else:
                # txt or csv
                with open(out_path, "w", encoding="utf-8") as f:
                    if fmt == "txt" and title:
                        f.write(f"{title}\n{'=' * len(title)}\n\n{body_text}\n")
                    else:
                        f.write(body_text + ("\n" if not body_text.endswith("\n") else ""))

            # On Vercel serverless, also persist <= 8 MB docs to MongoDB so any instance can serve /api/generated-docs/{fname}
            if os.environ.get("VERCEL"):
                try:
                    from database.db import is_mongo_active, get_mongo_db
                    if is_mongo_active() and os.path.exists(out_path) and os.path.getsize(out_path) <= 8 * 1024 * 1024:
                        with open(out_path, "rb") as rf:
                            b64 = base64.b64encode(rf.read()).decode("ascii")
                        get_mongo_db().generated_docs.update_one(
                            {"filename": fname},
                            {"$set": {"filename": fname, "content_b64": b64, "created_at": datetime.utcnow().isoformat()}},
                            upsert=True,
                        )
                except Exception:
                    pass

            download_url = f"/api/generated-docs/{fname}"
            return ToolResult(
                success=True,
                output=f"Created {fmt.upper()} document ({fname}): [⬇ Download {fname}]({download_url})",
                metadata={"path": out_path, "filename": fname, "doc_type": fmt, "download_url": download_url},
            )
        except Exception as exc:
            return ToolResult(success=False, output=None, error=f"Failed creating {fmt}: {exc}")


class DocumentCreatorPlugin(BasePlugin):
    def on_load(self) -> bool:
        return True

    def on_unload(self) -> bool:
        return True

    def get_tools(self) -> List[BaseTool]:
        return [CreateDocumentTool()]
