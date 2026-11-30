"""Reading files into sections with their exact place (fast readers; Docling cases are in tests/e2e)."""

import asyncio
from datetime import date

import pytest

from max.knowledge.extract import extract
from world import model
from world.dates import Clock
from world.make import files


@pytest.fixture(scope="module")
def made(tmp_path_factory):
    out = tmp_path_factory.mktemp("files")
    return {(m["file"], m["v"]): m for m in files.make_all(model.load(), Clock(date(2026, 11, 27)), out)}


def read(made, fid, v=1, see=None):
    m = made[(fid, v)]
    return asyncio.run(extract(m["path"], m["name"], see))


def test_excel_rows_with_header_and_sheet_summary(made):
    sections, info = read(made, "parts-prices", 2)
    assert info["quality"] == "ok" and info["method"] == "openpyxl"
    rows = next(s for s in sections if s["where"] == {"sheet": "Memory", "rows": [2, 4]})
    assert rows["text"].splitlines()[0] == "| Part | Sep | Oct | Nov |"            # header kept on top
    assert "| 32 GB DDR5-5600 | 13100 | 14200 | 16900 |" in rows["text"]
    summary = next(s for s in sections if s["where"] == {"sheet": "Memory orders"})
    assert "4 rows" in summary["text"] and "Line total" in summary["text"]


def test_slides_with_notes_and_pictures_read_by_vision(made):
    seen = []

    async def see(data, mime, context):
        seen.append(context)
        return "Units built per week: Week 1: 400, Week 2: 600, Week 3: 700, Week 4: 700"

    sections, info = read(made, "launch-deck", 2, see)
    assert "vision" in info["method"] and seen == ["slide 3 of 'Launch plan Raptor X9.pptx'"]
    by_slide = {s["where"]["slide"]: s for s in sections}
    assert "Launch: Fri 15 Jan" in by_slide[2]["text"]
    assert "[Picture] Units built per week" in by_slide[3]["text"]
    assert "Speaker notes: Production confirmed" in by_slide[3]["text"]


def test_without_vision_slides_still_read(made):
    sections, info = read(made, "launch-deck", 2, None)
    assert info["method"] == "python-pptx" and len(sections) == 4


def test_a_picture_file_is_read_by_vision(made):
    async def see(data, mime, context):
        return f"{mime} {context}"

    sections, info = read(made, "whiteboard", 1, see)
    assert info["method"] == "vision" and sections[0]["text"] == "image/jpeg the picture 'Whiteboard launch timeline.jpg'"


def test_a_broken_file_never_stops_reading(tmp_path):
    bad = tmp_path / "broken.xlsx"
    bad.write_bytes(b"not a spreadsheet")
    sections, info = asyncio.run(extract(bad, bad.name))
    assert sections == [] and info["quality"] == "failed" and info["note"]
    odd = tmp_path / "notes.xyz"
    odd.write_text("x")
    assert asyncio.run(extract(odd, odd.name))[1]["quality"] == "failed"


def test_ai_vision_failure_falls_back_to_ocr_and_is_retried(made, monkeypatch):
    """Budget used up / provider down: the pictures are read by OCR now and the file is read again later."""
    from max.knowledge import extract as ex

    monkeypatch.setattr(ex, "ocr_picture", lambda data: "Week 3: 700 (by OCR)")

    async def broken(data, mime, context):
        raise RuntimeError("LLMError: daily budget reached")
    sections, info = read(made, "launch-deck", 2, see=broken)
    assert info["quality"] == "retry" and "budget" in info["note"]
    assert "by OCR" in " ".join(s["text"] for s in sections)
    assert ex.OCR_ONLY + "Week 3: 700 (by OCR)" in " ".join(s["text"] for s in sections)   # labelled: values unsure


def test_pictures_beyond_the_limit_are_read_by_ocr(made, monkeypatch):
    from max.knowledge import extract as ex

    monkeypatch.setattr(ex, "ocr_picture", lambda data: "ocr text")
    asked = []

    async def see(data, mime, context):
        asked.append(context)
        return "vision text"
    m = made[("launch-deck", 2)]
    sections, info = asyncio.run(extract(m["path"], m["name"], see, max_pictures=0))
    assert asked == [] and "ocr text" in " ".join(s["text"] for s in sections)


def test_a_file_over_the_size_limit_is_not_read(made):
    m = made[("launch-deck", 2)]
    sections, info = asyncio.run(extract(m["path"], m["name"], max_mb=0.000001))
    assert sections == [] and info["quality"] == "failed" and "too big" in info["note"]


def test_missing_models_mean_try_again_later(made, monkeypatch):
    from max.knowledge import extract as ex

    def missing(path):
        raise ex.ModelsMissing("run `python run.py models` once")
    monkeypatch.setattr(ex, "read_docx", missing)
    m = next(v for (fid, _), v in made.items() if v["name"].endswith(".docx"))
    sections, info = asyncio.run(extract(m["path"], m["name"]))
    assert info["quality"] == "retry"
