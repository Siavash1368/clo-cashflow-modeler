"""Parsing of EDGAR HTML filings (indentures, exhibits) into text, sections and tables."""

from __future__ import annotations

from pathlib import Path

import pandas as pd

from clo_modeler.exceptions import not_implemented


class HTMLDocumentParser:
    """Turns a locally stored HTML filing into navigable text, sections and tables.

    Requires the optional ``extraction`` dependency group
    (``pip install -e ".[extraction]"``) for BeautifulSoup/lxml; imported lazily.

    Attributes:
        path: Local path of the downloaded document (never fetched here).
        document_id: Identifier in docs/SOURCE_REGISTER.md.

    State ownership: caches parsed content on the instance once implemented.
    """

    def __init__(self, path: Path, document_id: str) -> None:
        self.path = Path(path)
        self.document_id = document_id

    def load(self) -> None:
        """Read and parse the HTML file. Phase 9."""
        raise not_implemented("HTMLDocumentParser.load", phase=9, dependency="Downloaded source")

    def extract_text(self) -> str:
        """Plain text with page/section boundaries preserved where possible. Phase 9."""
        raise not_implemented("HTMLDocumentParser.extract_text", phase=9)

    def extract_sections(self) -> dict[str, str]:
        """Map section headings (e.g. ``"Section 11.1"``) to their text. Phase 9.

        Dependency: heading conventions of the specific filing.
        """
        raise not_implemented("HTMLDocumentParser.extract_sections", phase=9)

    def extract_tables(self) -> list[pd.DataFrame]:
        """All HTML tables as DataFrames (capital structure, fee tables, ...). Phase 9."""
        raise not_implemented("HTMLDocumentParser.extract_tables", phase=9)


__all__ = ["HTMLDocumentParser"]
