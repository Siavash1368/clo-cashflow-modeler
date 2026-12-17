"""Deterministic, pattern-based extraction of defined terms and numeric fields.

Two layers:

1. :meth:`RegexExtractor.extract_defined_terms` splits Article I into
   ``"Defined Term": definition`` pairs (quotes are normalised to ``"`` by the
   parser).
2. Field patterns (:data:`DEFAULT_FIELD_RULES`) locate a value inside a named
   definition (or the whole text) and normalise it to a typed value.

Every result is an :class:`ExtractedField` with the matched text, the source
definition, method ``"regex"`` and verification status ``"unverified"``:
extraction proposes, a reviewer (or :mod:`clo_modeler.validation.contractual`)
confirms.
"""

from __future__ import annotations

import re
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from typing import Any

from clo_modeler.extraction.normalize import (
    parse_date,
    parse_money,
    parse_month_year,
    parse_percent,
)

_DEFINITION_RE = re.compile(r'"\s*([A-Z][^"]{1,90}?)\s*"\s*:\s*')


@dataclass(frozen=True, slots=True)
class ExtractedField:
    """One field pulled from a document, with provenance.

    Attributes:
        name: Target field (e.g. ``"reinvestment_period_end"``).
        raw_text: Exact matched text (short span).
        value: Parsed value (``None`` if parsing failed).
        document_id: Source register id.
        section: Section / definition in which it was found.
        method: ``"regex"``, ``"table"``, ``"ai"`` or ``"manual"``.
        confidence: 1.0 for unambiguous deterministic matches; lower for
            ambiguous, heuristic or AI results.
        verification_status: Always ``"unverified"`` until a reviewer approves.
        candidates: Alternative values when the match was ambiguous.
        note: Free text (parsing notes, conflicts).
    """

    name: str
    raw_text: str
    value: object | None
    document_id: str
    section: str | None = None
    method: str = "regex"
    confidence: float = 1.0
    verification_status: str = "unverified"
    candidates: tuple[Any, ...] = ()
    note: str = ""

    def as_dict(self) -> dict[str, Any]:
        """Flat dictionary (for DataFrames / CSV)."""
        return {
            "name": self.name,
            "value": self.value,
            "raw_text": self.raw_text,
            "document_id": self.document_id,
            "section": self.section,
            "method": self.method,
            "confidence": self.confidence,
            "verification_status": self.verification_status,
            "candidates": "; ".join(map(str, self.candidates)),
            "note": self.note,
        }


@dataclass(frozen=True, slots=True)
class FieldRule:
    """How to extract one field: definition to search, pattern and parser."""

    name: str
    definition: str | None
    pattern: str
    parser: Callable[[re.Match[str]], Any]
    section_label: str = ""
    multi: bool = False


def _g1(parse: Callable[[str], Any]) -> Callable[[re.Match[str]], Any]:
    return lambda m: parse(m.group(1))


def _class_percentages(m: re.Match[str]) -> dict[str, float]:
    """Per-class percentages from a definition.

    ``(a) For the Class A Notes and the Class B Notes, 137.1%; (b) ...``
    -> ``{"A/B": 1.371, ...}``.
    """
    out: dict[str, float] = {}
    for clause in re.finditer(r"[Ff]or the (Class [^,;]+?),\s*(\d+(?:\.\d+)?)%", m.group(0)):
        classes = re.findall(r"Class ([A-Z](?:-\d)?)", clause.group(1))
        out["/".join(classes)] = float(clause.group(2)) / 100.0
    return out


DEFAULT_FIELD_RULES: tuple[FieldRule, ...] = (
    FieldRule("closing_date", "Closing Date", r"^([A-Z][a-z]+ \d{1,2}, \d{4})", _g1(parse_date)),
    FieldRule(
        "non_call_period_end",
        "Non-Call Period",
        r"to but excluding ([A-Z][a-z]+ \d{1,2}, \d{4})",
        _g1(parse_date),
    ),
    FieldRule(
        "stated_maturity_month",
        "Stated Maturity",
        r"Secured Notes of any Class, the Payment Date in ([A-Z][a-z]+ \d{4})",
        _g1(parse_month_year),
    ),
    FieldRule(
        "reinvestment_period_end_month",
        "Reinvestment Period",
        r"\(i\) the Payment Date in ([A-Z][a-z]+ \d{4})",
        _g1(parse_month_year),
    ),
    FieldRule(
        "payment_day",
        "Payment Date",
        r"the (\d{1,2})(?:st|nd|rd|th) day of",
        lambda m: int(m.group(1)),
    ),
    FieldRule(
        "first_payment_month",
        "Payment Date",
        r"commencing in ([A-Z][a-z]+ \d{4})",
        _g1(parse_month_year),
    ),
    FieldRule(
        "determination_offset_business_days",
        "Collection Period",
        r"close of business on the (tenth|eighth|ninth|seventh|fifth|\d+(?:th)?) "
        r"Business Day prior",
        lambda m: {"fifth": 5, "seventh": 7, "eighth": 8, "ninth": 9, "tenth": 10}.get(
            m.group(1).lower(), int(re.sub(r"\D", "", m.group(1)) or 0)
        ),
    ),
    FieldRule(
        "target_initial_par",
        "Target Initial Par Amount",
        r"(U\.S\.\$[\d,]+)",
        _g1(parse_money),
    ),
    FieldRule(
        "required_oc_ratios",
        "Required Overcollateralization Ratio",
        r".+",
        _class_percentages,
    ),
    FieldRule(
        "required_ic_ratios",
        "Required Interest Coverage Ratio",
        r".+",
        _class_percentages,
    ),
    FieldRule(
        "ccc_excess_threshold",
        "CCC Excess",
        r"over an amount equal to (\d+(?:\.\d+)?%) of the Collateral Principal Amount",
        _g1(parse_percent),
    ),
    FieldRule(
        "admin_expense_cap_bps",
        "Administrative Expense Cap",
        r"\(a\) (\d+\.\d+%) per annum",
        lambda m: parse_percent(m.group(1)) * 10_000,
    ),
    FieldRule(
        "admin_expense_cap_fixed_annual",
        "Administrative Expense Cap",
        r"\(b\) (U\.S\.\$[\d,]+) per annum",
        _g1(parse_money),
    ),
    FieldRule(
        "senior_management_fee_rate",
        "Collateral Management Fee",
        r"(\d+\.\d+%) per annum",
        _g1(parse_percent),
        multi=True,
    ),
    FieldRule(
        "eod_par_ratio",
        None,
        r"denominator of which is equal to the Aggregate Outstanding Amount of the Class A-1 "
        r"Notes, to equal or exceed (\d+(?:\.\d+)?%)",
        _g1(parse_percent),
        section_label="Section 5.1(g)",
    ),
)


class RegexExtractor:
    """Applies named regular expressions to document text.

    Attributes:
        patterns: Simple field name -> regex (one capture group) applied to the
            whole text; values are returned as strings.
        rules: Structured :class:`FieldRule` list (definition-scoped, typed).
    """

    def __init__(
        self,
        patterns: Mapping[str, str] | None = None,
        rules: tuple[FieldRule, ...] | None = None,
    ) -> None:
        self.patterns = dict(patterns or {})
        self.rules = DEFAULT_FIELD_RULES if rules is None else rules

    @staticmethod
    def extract_defined_terms(text: str) -> dict[str, str]:
        """Map each quoted defined term (``"Term": ...``) to its definition text.

        ``text`` should be whitespace-flattened with straight quotes. When a
        term is defined more than once the first definition is kept.
        """
        matches = list(_DEFINITION_RE.finditer(text))
        terms: dict[str, str] = {}
        for i, match in enumerate(matches):
            end = matches[i + 1].start() if i + 1 < len(matches) else len(text)
            terms.setdefault(match.group(1).strip(), text[match.end() : end].strip())
        return terms

    def extract(self, text: str, document_id: str) -> list[ExtractedField]:
        """Run simple patterns and structured rules over ``text``."""
        flat = re.sub(r"\s+", " ", text)
        out: list[ExtractedField] = []
        for name, pattern in self.patterns.items():
            matches = list(re.finditer(pattern, flat))
            if not matches:
                out.append(
                    ExtractedField(
                        name, "", None, document_id, confidence=0.0, note="pattern not found"
                    )
                )
                continue
            values = list(dict.fromkeys(m.group(1) for m in matches))
            out.append(
                ExtractedField(
                    name,
                    matches[0].group(0)[:240],
                    values[0],
                    document_id,
                    confidence=1.0 if len(values) == 1 else 0.5,
                    candidates=tuple(values) if len(values) > 1 else (),
                    note="" if len(values) == 1 else "ambiguous: several distinct matches",
                )
            )
        terms = self.extract_defined_terms(flat)
        for rule in self.rules:
            scope = terms.get(rule.definition, "") if rule.definition else flat
            section = f"Section 1.1 '{rule.definition}'" if rule.definition else rule.section_label
            if not scope:
                out.append(
                    ExtractedField(
                        rule.name,
                        "",
                        None,
                        document_id,
                        section,
                        confidence=0.0,
                        note="definition not found",
                    )
                )
                continue
            matches = list(re.finditer(rule.pattern, scope))
            if not matches:
                out.append(
                    ExtractedField(
                        rule.name,
                        "",
                        None,
                        document_id,
                        section,
                        confidence=0.0,
                        note="pattern not found in definition",
                    )
                )
                continue
            try:
                values = [rule.parser(m) for m in matches]
            except Exception as exc:
                out.append(
                    ExtractedField(
                        rule.name,
                        matches[0].group(0)[:240],
                        None,
                        document_id,
                        section,
                        confidence=0.0,
                        note=f"parse error: {exc}",
                    )
                )
                continue
            distinct = list(dict.fromkeys(map(repr, values)))
            ambiguous = len(distinct) > 1
            out.append(
                ExtractedField(
                    name=rule.name,
                    raw_text=matches[0].group(0)[:240],
                    value=values if (rule.multi and ambiguous) else values[0],
                    document_id=document_id,
                    section=section,
                    confidence=0.5 if ambiguous else 1.0,
                    candidates=tuple(values) if ambiguous else (),
                    note="multiple values found; human review required" if ambiguous else "",
                )
            )
        return out


__all__ = ["DEFAULT_FIELD_RULES", "ExtractedField", "FieldRule", "RegexExtractor"]
