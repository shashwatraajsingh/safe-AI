"""Check answer claims against standalone policy statements."""

import re
from collections.abc import Iterator
from dataclasses import dataclass
from io import StringIO
from itertools import groupby
from typing import Literal


_SENTENCE_BOUNDARY = re.compile(r"(?<=[.!?])\s+")
_BULLET_START = re.compile(
    r"(?m)(?:^|(?<=\r))[^\S\r\n]*(?:[-*+•]|\d+[.)])[^\S\r\n]+"
)


@dataclass(frozen=True)
class ClaimVerdict:
    claim: str
    status: Literal["supported", "not_supported"]
    evidence: str | None
    line: int | None
    reason: str


def _paragraphs(text: str) -> Iterator[tuple[int, str]]:
    lines = enumerate(StringIO(text, newline=""), start=1)
    for has_text, group in groupby(lines, key=lambda entry: bool(entry[1].strip())):
        if has_text:
            start, first = next(group)
            paragraph = first + "".join(line for _, line in group)
            yield start, paragraph.rstrip("\r\n")


def _normalize(text: str) -> str:
    return " ".join(text.strip().removesuffix(".").split())


def _claims(answer: str) -> Iterator[str]:
    for _, paragraph in _paragraphs(answer):
        for block in _BULLET_START.split(paragraph):
            block = block.strip()
            if block:
                yield from _SENTENCE_BOUNDARY.split(block)


def check(reference: str, answer: str) -> list[ClaimVerdict]:
    """Return one verdict for each claim, in answer order."""
    if not reference.strip():
        raise ValueError("The reference must contain text.")
    if not answer.strip():
        raise ValueError("The answer must contain text.")

    statements: dict[str, tuple[int, str]] = {}
    for line, paragraph in _paragraphs(reference):
        if not _SENTENCE_BOUNDARY.search(paragraph.strip()):
            statements.setdefault(_normalize(paragraph), (line, paragraph))

    verdicts = []
    for claim in _claims(answer):
        match = statements.get(_normalize(claim))
        if match is None:
            verdicts.append(
                ClaimVerdict(
                    claim=claim,
                    status="not_supported",
                    evidence=None,
                    line=None,
                    reason="No standalone policy statement supports this claim",
                )
            )
        else:
            line, evidence = match
            verdicts.append(
                ClaimVerdict(
                    claim=claim,
                    status="supported",
                    evidence=evidence,
                    line=line,
                    reason="Matches a standalone policy statement",
                )
            )
    return verdicts
