import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from company_research_agent import chunk_text


def test_short_text_stays_one_chunk():
    text = "This is a short piece of text."
    chunks = chunk_text(text, max_chars=500)
    assert len(chunks) == 1
    assert chunks[0] == text


def test_no_chunk_ever_exceeds_max_chars():
    """Regression test for the real bug we found: a 10,958-character block of
    continuous markdown got stored as a single chunk. No chunk should EVER
    exceed max_chars, regardless of how the source text is formatted."""
    long_text = "word " * 3000  # ~15,000 characters, no paragraph breaks at all
    chunks = chunk_text(long_text, max_chars=500)
    assert all(len(chunk) <= 500 for chunk in chunks)
    assert len(chunks) > 1


def test_markdown_headers_create_chunk_boundaries():
    text = "## First Section\nSome content here.\n## Second Section\nMore content here."
    chunks = chunk_text(text, max_chars=500)
    assert len(chunks) == 2
    assert "First Section" in chunks[0]
    assert "Second Section" in chunks[1]


def test_empty_text_returns_no_chunks():
    assert chunk_text("", max_chars=500) == []