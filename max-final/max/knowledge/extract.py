"""
Getting text out of files (07-rag.md Part 4): every file becomes sections, each with its exact place, plus a
quality label.

  sections, info = await extract(path, name, see=picture_reader_or_None)
  section = {"title": "Memory > rows 2-4", "where": {"sheet": "Memory", "rows": [2, 4]}, "text": "..."}
  info    = {"method": "openpyxl", "quality": "ok" | "partly_ocr" | "retry" | "failed", "note": "..."}

"retry": something that can pass later went wrong (AI vision failed, so OCR was used; Docling's models missing):
the file is read again at the next catch-up. "failed" is final for that version (broken file, no text, too big).

Readers: Excel cells (openpyxl, header repeated in every block of rows), PowerPoint slides with tables and speaker
notes (python-pptx), Word and PDF with headings, tables and OCR for scanned pages (Docling + RapidOCR), pictures
(charts, photos, pictures inside slides and PDFs) by AI vision when `see` is given (the switch is ON by default).
Original files are always kept, so everything can be read again with a better reader later.
"""

from __future__ import annotations

import asyncio
import io
import logging
import os
import re
import threading
from collections.abc import Awaitable, Callable
from pathlib import Path

from max.config import ROOT

log = logging.getLogger("max.knowledge")

ROWS_PER_BLOCK = 50
# see(picture_bytes, mime, context) -> what the picture shows, as text
See = Callable[[bytes, str, str], Awaitable[str]]

VISION_PROMPT = ("This picture is from {context}. Write what it shows, for a search index: transcribe every visible "
                 "text, label and number exactly as written; for a chart give its title and every label with its "
                 "value; for a photo describe what matters for work. Don't guess what you can't read. Plain text.")


def picture_reader(llm) -> See:
    """AI vision through Max's provider-neutral AI client."""
    async def see(data: bytes, mime: str, context: str) -> str:
        reply = await llm.ask(VISION_PROMPT.format(context=context), images=[(data, mime)], kind="vision",
                              max_output_tokens=800)
        return reply.text.strip()
    return see


# ---------------------------------------------------------------- Excel

def _cell(v) -> str:
    return "" if v is None else str(v).replace("|", "/").replace("\n", " ")


def read_xlsx(path: Path) -> list[dict]:
    from openpyxl import load_workbook

    wb = load_workbook(path, data_only=True, read_only=True)
    out = []
    for ws in wb.worksheets:
        rows = [[_cell(v) for v in r] for r in ws.iter_rows(values_only=True)]
        rows = [r for r in rows if any(c.strip() for c in r)]
        if not rows:
            continue
        header, body = rows[0], rows[1:]
        out.append({"title": f"{ws.title} (sheet summary)", "where": {"sheet": ws.title},
                    "text": f"Sheet {ws.title}: {len(body)} rows. Columns: {', '.join(h for h in header if h)}."})
        line = lambda r: "| " + " | ".join(r) + " |"  # noqa: E731
        table_head = [line(header), "|" + "---|" * len(header)]
        for start in range(0, len(body), ROWS_PER_BLOCK):
            block = body[start:start + ROWS_PER_BLOCK]
            first, last = start + 2, start + 1 + len(block)  # spreadsheet row numbers (row 1 = header)
            out.append({"title": f"{ws.title} > rows {first}-{last}", "where": {"sheet": ws.title, "rows": [first, last]},
                        "text": "\n".join(table_head + [line(r) for r in block])})
    return out


# ---------------------------------------------------------------- PowerPoint

def _shapes(shapes):
    for sh in shapes:
        if sh.shape_type == 6:  # a group
            yield from _shapes(sh.shapes)
        else:
            yield sh


def _pptx_slides(path: Path) -> list[tuple[int, str, list]]:
    """The slides as (number, title, parts); a part is text or a picture (bytes, mime). Runs in a thread."""
    from pptx import Presentation

    slides = []
    for n, slide in enumerate(Presentation(path).slides, start=1):
        parts, title = [], ""
        if slide.shapes.title is not None and slide.shapes.title.has_text_frame:
            title = slide.shapes.title.text_frame.text.strip()
        for sh in _shapes(slide.shapes):
            if sh.has_text_frame and sh.text_frame.text.strip():
                parts.append(sh.text_frame.text.strip())
            if getattr(sh, "has_table", False) and sh.has_table:
                rows = [[_cell(c.text) for c in r.cells] for r in sh.table.rows]
                parts += ["| " + " | ".join(r) + " |" for r in rows]
            if sh.shape_type == 13:  # a picture (e.g. a chart)
                parts.append((sh.image.blob, sh.image.content_type))
        if slide.has_notes_slide and slide.notes_slide.notes_text_frame.text.strip():
            parts.append("Speaker notes: " + slide.notes_slide.notes_text_frame.text.strip())
        slides.append((n, title, parts))
    return slides


async def read_pptx(path: Path, name: str, see: See | None) -> tuple[list[dict], int]:
    out, pictures = [], 0
    for n, title, parts in await asyncio.to_thread(_pptx_slides, path):
        texts = []
        for part in parts:
            if isinstance(part, tuple):
                if see is not None:
                    pictures += 1
                    texts.append(f"[Picture] {await see(part[0], part[1], f'slide {n} of {name!r}')}")
            else:
                texts.append(part)
        if texts:
            out.append({"title": f"slide {n}" + (f": {title}" if title else ""), "where": {"slide": n},
                        "text": "\n".join(dict.fromkeys(texts))})
    return out, pictures


# ---------------------------------------------------------------- Word and PDF (Docling)

MODELS_DIR = Path(os.environ.get("MAX_MODELS_DIR") or ROOT / "data" / "models") / "docling"
_converter = None
_converter_lock = threading.Lock()


class ModelsMissing(RuntimeError):
    pass


def prepare_models() -> Path:
    """Download Docling's models once (layout, tables, OCR) into Max's own folder (`python run.py models`)."""
    from docling.utils.model_downloader import download_models

    return download_models(output_dir=MODELS_DIR, with_layout=True, with_tableformer=True, with_rapidocr=True,
                           with_code_formula=False, with_picture_classifier=False)


def _docling():
    """One Docling converter for the whole program, using only the models in MODELS_DIR: it never asks the internet
    (a hanging model check once froze the reading, 30 Nov 2026)."""
    global _converter
    with _converter_lock:
        if _converter is None:
            if not MODELS_DIR.is_dir():
                raise ModelsMissing(f"Docling's models are missing in {MODELS_DIR}: run `python run.py models` once")
            os.environ.setdefault("HF_HUB_OFFLINE", "1")
            from docling.datamodel.base_models import InputFormat
            from docling.datamodel.pipeline_options import PdfPipelineOptions, RapidOcrOptions
            from docling.document_converter import DocumentConverter, PdfFormatOption

            opts = PdfPipelineOptions(artifacts_path=MODELS_DIR, do_ocr=True, ocr_options=RapidOcrOptions(),
                                      generate_picture_images=True, images_scale=2.0)
            _converter = DocumentConverter(format_options={InputFormat.PDF: PdfFormatOption(pipeline_options=opts)})
        return _converter


def _split_by_headings(md: str) -> list[tuple[str, str]]:
    """(heading, text) per heading section of a markdown text; text before the first heading gets ''."""
    out, heading, lines = [], "", []
    for line in md.splitlines():
        m = re.match(r"#{1,6}\s+(.*)", line)
        if m:
            if any(x.strip() for x in lines):
                out.append((heading, "\n".join(lines).strip()))
            heading, lines = m.group(1).strip(), []
        elif line.strip() != "<!-- image -->":
            lines.append(line)
    if any(x.strip() for x in lines):
        out.append((heading, "\n".join(lines).strip()))
    return out


def read_docx(path: Path) -> list[dict]:
    doc = _docling().convert(path).document
    return [{"title": heading or "start", "where": {"section": heading}, "text": (f"{heading}\n" if heading else "") + text}
            for heading, text in _split_by_headings(doc.export_to_markdown())]


def _pdf_pages(path: Path) -> list[tuple[str, bool, list[bytes]]]:
    """Each page as (text, had its own text, pictures as PNG). Docling + OCR; runs in a thread."""
    from pypdf import PdfReader

    has_text = [bool((p.extract_text() or "").strip()) for p in PdfReader(path).pages]
    doc = _docling().convert(path).document
    pictures: dict[int, list[bytes]] = {}
    for pic in doc.pictures:
        img = pic.get_image(doc)
        if img is not None:
            buf = io.BytesIO()
            img.save(buf, "PNG")
            pictures.setdefault(pic.prov[0].page_no if pic.prov else 1, []).append(buf.getvalue())
    return [(doc.export_to_markdown(page_no=n).replace("<!-- image -->", "").strip(), has_text[n - 1],
             pictures.get(n, [])) for n in range(1, len(has_text) + 1)]


async def read_pdf(path: Path, name: str, see: See | None) -> tuple[list[dict], str, str, int]:
    out, ocr_pages, empty, seen_count = [], [], [], 0
    for n, (text, had_text, pics) in enumerate(await asyncio.to_thread(_pdf_pages, path), start=1):
        if not had_text:
            ocr_pages.append(n)
        for png in pics:
            if see is not None:
                seen_count += 1
                text += "\n[Picture] " + await see(png, "image/png", f"page {n} of '{name}'")
        if not text.strip():
            empty.append(n)
            continue
        out.append({"title": f"page {n}", "where": {"page": n}, "text": text.strip()})
    quality = "failed" if not out else ("partly_ocr" if ocr_pages else "ok")
    note = ("; ".join(x for x in [f"OCR on page {', '.join(map(str, ocr_pages))}" if ocr_pages else "",
                                   f"nothing readable on page {', '.join(map(str, empty))}" if empty else ""] if x))
    return out, quality, note, seen_count


# ---------------------------------------------------------------- pictures

_ocr = None


def ocr_picture(data: bytes) -> str:
    """Text in a picture by OCR on this machine (used when AI vision is switched off). One OCR engine, reused."""
    global _ocr
    with _converter_lock:
        if _ocr is None:
            from rapidocr import RapidOCR

            logging.getLogger("RapidOCR").setLevel(logging.WARNING)
            _ocr = RapidOCR()
    result = _ocr(data)
    return "\n".join(getattr(result, "txts", None) or [])


# ---------------------------------------------------------------- one entry point

MIME = {"png": "image/png", "jpg": "image/jpeg", "jpeg": "image/jpeg"}


OCR_ONLY = "(picture read by OCR only: its words, not which number belongs to which bar or line) "


async def extract(path: Path, name: str, see: See | None = None, *, max_mb: float | None = None,
                  max_pictures: int | None = None) -> tuple[list[dict], dict]:
    """Sections of one file + how it went. Never raises: a file that can't be read gets quality 'failed' (final)
    or 'retry' (can pass later). A picture the AI can't read (budget, network) is read by OCR instead."""
    ext = name.rsplit(".", 1)[-1].lower()
    if max_mb is not None and path.stat().st_size > max_mb * 1024 * 1024:
        return [], {"method": "none", "quality": "failed",
                    "note": f"too big to read ({path.stat().st_size / 1024 / 1024:.0f} MB; limit {max_mb:g} MB)"}
    vision_errors: list[str] = []
    used = 0

    async def careful(data: bytes, mime: str, context: str) -> str:
        nonlocal used
        used += 1
        if max_pictures is None or used <= max_pictures:
            try:
                return await see(data, mime, context)
            except Exception as e:  # AI vision failed: OCR now, AI again at the next catch-up
                vision_errors.append(f"{type(e).__name__}: {str(e)[:80]}")
        # Found 30 Nov 2026: OCR of a chart gives its words and axis numbers, not which value belongs to which bar.
        # The label tells whoever reads the piece (Max) not to take values off it.
        return OCR_ONLY + await asyncio.to_thread(ocr_picture, data)

    sections, info = await _extract(path, name, ext, careful if see is not None else None)
    if vision_errors and info["quality"] != "failed":
        info = {**info, "quality": "retry",
                "note": f"AI vision failed on {len(vision_errors)} picture(s) ({vision_errors[0]}); read by OCR "
                        f"for now, tried again at the next catch-up"}
    return sections, info


async def _extract(path: Path, name: str, ext: str, see: See | None) -> tuple[list[dict], dict]:
    try:
        if ext == "xlsx":
            sections, info = await asyncio.to_thread(read_xlsx, path), {"method": "openpyxl"}
        elif ext == "pptx":
            sections, pictures = await read_pptx(path, name, see)
            info = {"method": "python-pptx" + (" + vision" if pictures else "")}
        elif ext == "docx":
            sections, info = await asyncio.to_thread(read_docx, path), {"method": "docling"}
        elif ext == "pdf":
            sections, quality, note, pictures = await read_pdf(path, name, see)
            return sections, {"method": "docling" + (" + vision" if pictures else ""), "quality": quality, "note": note}
        elif ext in MIME:
            data = path.read_bytes()
            if see is not None:
                text, method = await see(data, MIME[ext], f"the picture '{name}'"), "vision"
            else:
                text, method = await asyncio.to_thread(ocr_picture, data), "rapidocr"
            sections = [{"title": "picture", "where": {"image": True}, "text": text}] if text.strip() else []
            info = {"method": method}
        else:
            return [], {"method": "none", "quality": "failed", "note": f"no reader for .{ext} files"}
    except ModelsMissing as e:  # fixed by `run.py models`: read again at the next catch-up
        return [], {"method": "error", "quality": "retry", "note": str(e)}
    except Exception as e:  # a broken or odd file must never stop the reading of the others
        log.warning("could not read %s: %s", name, e)
        return [], {"method": "error", "quality": "failed", "note": f"{type(e).__name__}: {str(e)[:150]}"}
    return sections, {**info, "quality": "ok" if sections else "failed", "note": "" if sections else "no text found"}
