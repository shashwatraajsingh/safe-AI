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
_RETURN_MENTION = re.compile(r"\breturn(?:s|ed|ing|able)?\b", re.IGNORECASE)
_DEADLINE = r"(?P<deadline>(?P<number>[0-9]+) (?P<unit>day|week|month|hour)s?)"
_RETURN_POLICY = re.compile(
    r"(?:Only )?(?P<condition>[Uu]nopened|[Oo]pened) items "
    rf"can be (?P<action>return)ed within {_DEADLINE}"
)
_RETURN_CLAIM = re.compile(
    rf"You have {_DEADLINE} to (?P<action>return) an? "
    r"(?:(?P<condition>unopened|opened) )?item"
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


def _compare_return_window(
    claim: str,
    source: tuple[int, str],
    policy: re.Match[str],
    answer: re.Match[str],
) -> ClaimVerdict:
    line, evidence = source
    condition = policy["condition"].lower()
    if answer["condition"] is None:
        reason = (
            f"Policy line {line} requires {condition} items. "
            "The claim omits that eligibility condition"
        )
    elif answer["condition"] != condition:
        reason = (
            f"Policy line {line} applies to {condition} items. "
            f"The claim says {answer['condition']}"
        )
    elif (answer["number"], answer["unit"]) != (policy["number"], policy["unit"]):
        reason = (
            f"Policy line {line} allows {policy['deadline']}. "
            f"The claim says {answer['deadline']}"
        )
    else:
        return ClaimVerdict(
            claim, "supported", evidence, line,
            "Matches the policy's return eligibility and deadline",
        )
    return ClaimVerdict(claim, "not_supported", None, None, reason)


def check(reference: str, answer: str) -> list[ClaimVerdict]:
    """Return one verdict for each claim, in answer order."""
    if not reference.strip():
        raise ValueError("The reference must contain text.")
    if not answer.strip():
        raise ValueError("The answer must contain text.")

    statements: dict[str, tuple[int, str]] = {}
    return_paragraphs = []
    for line, paragraph in _paragraphs(reference):
        if _RETURN_MENTION.search(paragraph):
            return_paragraphs.append((line, paragraph))
        if not _SENTENCE_BOUNDARY.search(paragraph.strip()):
            statements.setdefault(_normalize(paragraph), (line, paragraph))

    # Other return-related text can carry a competing rule the parser cannot read.
    return_source = return_paragraphs[0] if len(return_paragraphs) == 1 else None
    return_policy = _RETURN_POLICY.fullmatch(_normalize(return_source[1])) if return_source else None

    verdicts = []
    for claim in _claims(answer):
        normalized = _normalize(claim)
        if return_source is not None and return_policy is not None:
            return_answer = _RETURN_CLAIM.fullmatch(normalized)
            if return_answer is not None and return_answer["action"] == return_policy["action"]:
                verdicts.append(
                    _compare_return_window(claim, return_source, return_policy, return_answer)
                )
                continue

        match = statements.get(normalized)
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
