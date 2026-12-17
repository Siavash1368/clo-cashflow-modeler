"""Document extraction: HTML parsing, regex and (optional) AI-assisted extraction."""

from clo_modeler.extraction.ai_extractor import AIExtractor, LLMProvider, OfflineRegexProvider
from clo_modeler.extraction.html_parser import HTMLDocumentParser
from clo_modeler.extraction.pipeline import ExtractionPipeline, ReviewDecision
from clo_modeler.extraction.regex_extractor import ExtractedField, RegexExtractor

__all__ = [
    "AIExtractor",
    "ExtractedField",
    "ExtractionPipeline",
    "HTMLDocumentParser",
    "LLMProvider",
    "OfflineRegexProvider",
    "RegexExtractor",
    "ReviewDecision",
]
