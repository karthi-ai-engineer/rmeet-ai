"""Docling on the world's Word and PDF files: headings, tables, OCR on scans, pictures handed to vision.
(Here, not in unit tests: Docling takes a few seconds to load its models.)"""

import asyncio
from concurrent.futures import ThreadPoolExecutor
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
    """On its own thread: the browser tests keep Playwright's event loop running on this one."""
    m = made[(fid, v)]
    with ThreadPoolExecutor(1) as pool:
        return pool.submit(asyncio.run, extract(m["path"], m["name"], see)).result()


def test_scanned_pdf_is_read_by_ocr(made):
    sections, info = read(made, "nda-scan")
    assert info["quality"] == "partly_ocr" and "OCR on page 1" in info["note"]
    text = sections[0]["text"]
    assert "Term: 3 years" in text and "Daniel Okafor" in text and sections[0]["where"] == {"page": 1}


def test_pdf_table_stays_a_table(made):
    sections, _ = read(made, "brightcore-quote")
    assert "| RX-5080 Ultra" in sections[0]["text"] and "58,280" in sections[0]["text"]


def test_pdf_chart_goes_to_vision(made):
    async def see(data, mime, context):
        return "Thirdwave market share: Q1 6.2, Q2 6.9, Q3 7.4, Q4 8.1"

    sections, info = read(made, "market-report", 1, see)
    assert "vision" in info["method"] and "[Picture] Thirdwave market share" in sections[0]["text"]


def test_long_word_file_split_by_headings(made):
    sections, info = read(made, "expense-policy")
    assert info["method"] == "docling" and len(sections) >= 54
    hotels = next(s for s in sections if "18,000 yen per night" in s["text"])
    assert hotels["where"]["section"].startswith("23. Hotels")
