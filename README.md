# Grounded or Not

Check which claims in a support answer have textual support in a reference
policy. Requires Python 3.10 or later and uses only the standard library.

## Run the demo

From the project root, with `python3` pointing to Python 3.10 or later, run

```sh
python3 checker.py examples/policy.txt examples/mixed.txt
```

```text
SUPPORTED: Unopened items can be returned within 30 days.
  Policy line 1: Unopened items can be returned within 30 days.
NOT SUPPORTED: Return shipping is free.
  No standalone policy statement supports this claim.
```

The CLI takes the reference path first and the answer path second. Both files
must be UTF-8. A completed check exits with status 0 even when claims are
flagged. Usage and input errors exit with a nonzero status.

In Python, import `check` from `checker` and call
`check(reference_text, answer_text)` with two strings. It returns a list of
frozen `ClaimVerdict` objects in answer order.

## Run the tests

```sh
python3 -m unittest -v
```

## How matching works

Put each policy statement in its own paragraph, with a blank line between
paragraphs. The checker compares each whole answer claim with eligible one-sentence
paragraphs. It collapses whitespace and allows an optional final period. Numbers,
units, case, internal punctuation, negation, and qualifiers must match. A paragraph
with multiple sentences is ineligible, so a sentence cannot be cited in isolation
from a neighboring qualification. When eligible statements repeat, the first one
supplies the evidence.

The three synthetic answers exercise different outcomes.

| Example | Expected result |
| --- | --- |
| `supported.txt` | The unopened-item rule matches the policy at line 1. |
| `unsupported.txt` | The answer changes the return deadline from 30 to 60 days. |
| `mixed.txt` | The return deadline matches. The policy mentions outbound shipping, so it cannot support free return shipping. |

## Limits and next step

**Not supported** means the checker could not establish support from the supplied
policy. A flagged claim can still be true. A close paraphrase such as “You have
30 days to return an item if it’s still sealed” can be flagged. Claim splitting
uses punctuation, bullets, and blank lines, so it can misread abbreviations or
leave multiple assertions in a single compound claim. Each policy paragraph is
considered independently. The checker does not resolve exceptions or conflicts
across paragraphs.

Before enabling semantic entailment, evaluate it on labeled examples of real
paraphrases, changed amounts, negation, and missing qualifiers. Measure how often
it incorrectly approves an unsupported claim.
