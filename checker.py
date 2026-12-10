"""Check answer claims against standalone policy statements."""

import argparse
import re
from collections.abc import Iterator
from dataclasses import dataclass
from io import StringIO
from itertools import groupby
from pathlib import Path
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


def _read_utf8(path: Path) -> str:
    try:
        return path.read_bytes().decode("utf-8")
    except UnicodeDecodeError as error:
        raise ValueError(f"{path} must contain valid UTF-8 text.") from error


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("reference", type=Path, help="UTF-8 policy file")
    parser.add_argument("answer", type=Path, help="UTF-8 answer file")
    args = parser.parse_args()
    try:
        verdicts = check(_read_utf8(args.reference), _read_utf8(args.answer))
    except (OSError, ValueError) as error:
        parser.error(str(error))

    for verdict in verdicts:
        if verdict.status == "supported":
            print(f"SUPPORTED: {verdict.claim}")
            print(f"  Policy line {verdict.line}: {verdict.evidence}")
        else:
            print(f"NOT SUPPORTED: {verdict.claim}")
            print(f"  {verdict.reason}.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
