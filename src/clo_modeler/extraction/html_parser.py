"""Parsing of EDGAR HTML filings (indentures, exhibits) into text, sections and tables."""

from __future__ import annotations

import hashlib
import re
import warnings
from pathlib import Path

import pandas as pd

from clo_modeler.exceptions import DataExtractionError

_SECTION_RE = re.compile(r"(?m)^[ \t]*Section[ \t]+(\d+\.\d+)[ \t]*\n[ \t]*([A-Z][^\n]{2,120})\n")
"""Operative heading: ``Section 11.1`` on its own line followed by a capitalised
title line. Cross-references (followed by punctuation) and table-of-contents
entries (title on the same line) do not match."""


class HTMLDocumentParser:
    """Turns a locally stored HTML filing into navigable text, sections and tables.

    Uses BeautifulSoup (``lxml`` parser when installed, else the standard
    library parser). Documents are read from disk only — retrieval is done by
    ``scripts/fetch_sec_documents.py`` under the SEC fair-access policy.

    Attributes:
        path: Local path of the downloaded document.
        document_id: Identifier in docs/SOURCE_REGISTER.md.
        sha256: Hash of the file bytes (set by :meth:`load`).

    State ownership: caches parsed content on the instance.
    """

    def __init__(self, path: Path | None, document_id: str) -> None:
        self.path = Path(path) if path is not None else None
        self.document_id = document_id
        self.sha256: str | None = None
        self._html: str | bytes | None = None
        self._text: str | None = None
        self._soup: object | None = None

    @classmethod
    def from_html(cls, html: str, document_id: str) -> HTMLDocumentParser:
        """Build a parser from an HTML string (tests, notebooks)."""
        parser = cls(None, document_id)
        parser._html = html
        parser.sha256 = hashlib.sha256(html.encode("utf-8")).hexdigest()
        return parser

    def load(self) -> None:
        """Read and parse the HTML file."""
        from bs4 import BeautifulSoup, XMLParsedAsHTMLWarning

        if self._html is None:
            if self.path is None or not self.path.is_file():
                raise DataExtractionError(f"document not found: {self.path}")
            raw = self.path.read_bytes()
            self.sha256 = hashlib.sha256(raw).hexdigest()
            self._html = raw  # bytes: BeautifulSoup detects the declared encoding
        try:
            import lxml  # noqa: F401

            features = "lxml"
        except ImportError:  # pragma: no cover
            features = "html.parser"
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", XMLParsedAsHTMLWarning)
            soup = BeautifulSoup(self._html, features)
        for tag in soup(["script", "style"]):
            tag.decompose()
        self._soup = soup
        text = soup.get_text("\n")
        # Normalise quotation marks; some EDGAR filings carry U+FFFD where a
        # curly quote was intended, so it is treated as a quote as well.
        for char, repl in (
            ("\u201c", '"'),
            ("\u201d", '"'),
            ("\ufffd", '"'),
            ("\u2018", "'"),
            ("\u2019", "'"),
        ):
            text = text.replace(char, repl)
        text = re.sub(r"[ \t\xa0]+", " ", text)
        text = re.sub(r"\n\s*\n+", "\n", text)
        self._text = text

    def _ensure(self) -> None:
        if self._text is None:
            self.load()

    def extract_text(self) -> str:
        """Plain text with line structure preserved (one block per line)."""
        self._ensure()
        assert self._text is not None
        return self._text

    def flat_text(self) -> str:
        """Text with all whitespace collapsed to single spaces (for regexes)."""
        return re.sub(r"\s+", " ", self.extract_text())

    def extract_sections(self) -> dict[str, str]:
        """Map ``"Section 11.1"`` headings to their body text.

        Headings also appear in the table of contents (followed by page
        numbers); for each section number the longest body is kept, which is
        the operative text.
        """
        text = self.extract_text()
        matches = list(_SECTION_RE.finditer(text))
        sections: dict[str, str] = {}
        for i, match in enumerate(matches):
            end = matches[i + 1].start() if i + 1 < len(matches) else len(text)
            body = re.sub(r"\s+", " ", text[match.start() : end]).strip()
            key = f"Section {match.group(1)}"
            if len(body) > len(sections.get(key, "")):
                sections[key] = body
        return sections

    def extract_tables(self) -> list[pd.DataFrame]:
        """All HTML tables as DataFrames of stripped cell text (empty rows dropped)."""
        self._ensure()
        tables = []
        for table in self._soup.find_all("table"):  # type: ignore[union-attr]
            rows = []
            for tr in table.find_all("tr"):
                cells = [
                    re.sub(r"\s+", " ", td.get_text(" ")).strip()
                    for td in tr.find_all(["td", "th"])
                ]
                cells = [c for c in cells if c]
                if cells:
                    rows.append(cells)
            if rows:
                width = max(len(r) for r in rows)
                tables.append(pd.DataFrame([r + [""] * (width - len(r)) for r in rows]))
        return tables

    def find_table(self, *keywords: str) -> pd.DataFrame | None:
        """First table whose text contains every keyword (case-insensitive)."""
        for table in self.extract_tables():
            blob = " ".join(table.astype(str).to_numpy().ravel()).lower()
            if all(k.lower() in blob for k in keywords):
                return table
        return None


__all__ = ["HTMLDocumentParser"]
