"""Optional, provider-independent AI-assisted extraction.

Design constraints:

* No AI SDK or credential is required by the package; a provider is any object
  implementing :class:`LLMProvider` (``complete(prompt) -> str``).
* Every AI output is an *unverified candidate* with ``method="ai"``; it is
  grounded by checking that the quoted supporting text actually occurs in the
  document (confidence 0.6 if grounded, 0.2 if not) and can never enter the
  engine as verified without human review (see
  :class:`clo_modeler.extraction.pipeline.ExtractionPipeline`).
* :class:`OfflineRegexProvider` is a deterministic stand-in that answers the
  same prompt format from the regex extractor, so the AI path can be
  demonstrated and tested offline. It is labelled as such in every output.
"""

from __future__ import annotations

import json
import re
from typing import Protocol, runtime_checkable

from clo_modeler.exceptions import DataExtractionError
from clo_modeler.extraction.regex_extractor import ExtractedField, RegexExtractor

PROMPT_TEMPLATE = """You extract contractual terms from a CLO indenture.
Return ONLY a JSON object. For each requested field give
{{"value": <value or null>, "quote": "<verbatim supporting text, <= 200 chars>"}}.
Do not guess; use null when the document does not state the value.
Fields: {fields}
Document text:
<<<
{text}
>>>"""


@runtime_checkable
class LLMProvider(Protocol):
    """Minimal provider interface (implement for any vendor's API)."""

    name: str

    def complete(self, prompt: str) -> str:
        """Return the model's text completion for ``prompt``."""
        ...


class OfflineRegexProvider:
    """Deterministic offline provider: answers via :class:`RegexExtractor`.

    Used to exercise the AI code path without network access or credentials.
    Not a language model.
    """

    name = "offline-regex-mock"

    def complete(self, prompt: str) -> str:
        """Parse the prompt, run the regex extractor, return the JSON contract."""
        fields_line = re.search(r"Fields: (.*)", prompt)
        text_match = re.search(r"<<<\n(.*)\n>>>", prompt, re.DOTALL)
        if not fields_line or not text_match:
            raise DataExtractionError("prompt does not follow PROMPT_TEMPLATE")
        wanted = [f.strip() for f in fields_line.group(1).split(",")]
        found = {f.name: f for f in RegexExtractor().extract(text_match.group(1), "AI")}
        answer = {}
        for name in wanted:
            item = found.get(name)
            answer[name] = {
                "value": None if item is None else _jsonable(item.value),
                "quote": "" if item is None else item.raw_text,
            }
        return json.dumps(answer)


def _jsonable(value: object) -> object:
    if isinstance(value, tuple):
        return list(value)
    if hasattr(value, "isoformat"):
        return value.isoformat()
    return value


class AIExtractor:
    """Provider-agnostic interface for model-assisted field extraction.

    Attributes:
        provider: Configured provider, or ``None`` (default: disabled).
        max_chars: Maximum document characters sent in one prompt.
    """

    def __init__(self, provider: LLMProvider | None = None, max_chars: int = 60_000) -> None:
        self.provider = provider
        self.max_chars = max_chars

    @property
    def enabled(self) -> bool:
        """Whether a provider has been configured."""
        return self.provider is not None

    def build_prompt(self, text: str, fields: list[str]) -> str:
        """Prompt sent to the provider (document truncated to ``max_chars``)."""
        return PROMPT_TEMPLATE.format(fields=", ".join(fields), text=text[: self.max_chars])

    def extract(self, text: str, fields: list[str], document_id: str) -> list[ExtractedField]:
        """Propose values for ``fields`` from ``text`` (unverified candidates).

        Raises :class:`DataExtractionError` if no provider is configured or the
        response is not valid JSON.
        """
        if self.provider is None:
            raise DataExtractionError(
                "AIExtractor has no provider configured; the deterministic RegexExtractor "
                "is the default extraction path."
            )
        raw = self.provider.complete(self.build_prompt(text, fields))
        try:
            payload = json.loads(raw)
        except json.JSONDecodeError as exc:
            raise DataExtractionError(f"provider returned invalid JSON: {exc}") from exc
        flat = re.sub(r"\s+", " ", text)
        out = []
        for name in fields:
            item = payload.get(name) or {}
            quote = str(item.get("quote") or "")
            grounded = bool(quote) and re.sub(r"\s+", " ", quote) in flat
            out.append(
                ExtractedField(
                    name=name,
                    raw_text=quote[:240],
                    value=item.get("value"),
                    document_id=document_id,
                    method="ai",
                    confidence=0.6 if grounded else 0.2,
                    note=(
                        f"provider={getattr(self.provider, 'name', 'unknown')}; "
                        + ("quote found in document" if grounded else "quote NOT found in document")
                    ),
                )
            )
        return out


__all__ = ["PROMPT_TEMPLATE", "AIExtractor", "LLMProvider", "OfflineRegexProvider"]
