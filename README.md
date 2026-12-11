# Grounded or Not

Check which claims in a support answer have textual support in a reference
policy. Requires Python 3.10 or later and uses only the standard library.

## Run the demo

From the project root, with `python3` pointing to Python 3.10 or later, run

```sh
python3 checker.py examples/return-policy.txt examples/return-pair.txt
```

```text
SUPPORTED: You have 30 days to return an unopened item.
  Policy line 1: Only unopened items can be returned within 30 days.
NOT SUPPORTED: You have 30 days to return an opened item.
  Policy line 1 applies to unopened items. The claim says opened.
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
paragraphs. The return-window check compares the action, item condition, and
deadline when both texts fit its patterns and a standalone rule is the only
paragraph mentioning returns. A rejection can explain the mismatch and cite the
relevant policy line. The evidence field stays empty for rejected claims.

For other claims, the checker compares each whole claim with eligible
one-sentence paragraphs. Exact matching collapses whitespace and allows an
optional final period. Numbers, units, case, internal punctuation, negation, and
qualifiers must match. A paragraph with multiple sentences stays together and is
ineligible. When eligible statements repeat, the first one supplies the evidence.

The original synthetic answers use `examples/policy.txt`.

| Example | Expected result |
| --- | --- |
| `supported.txt` | The unopened-item rule matches the policy at line 1. |
| `unsupported.txt` | The answer changes the return deadline from 30 to 60 days. |
| `mixed.txt` | The return deadline matches. The policy mentions outbound shipping, so it cannot support free return shipping. |

## Limits and next step

**Not supported** means the checker could not establish support from the supplied
policy. A flagged claim can still be true. The paraphrase check covers a small
family of return-window statements about opened or unopened items. General
semantic equivalence and exceptions spread across paragraphs are outside its
scope. For example, “You have 30 days to return an item if it’s still sealed”
can be flagged. Claim splitting uses punctuation, bullets, and blank lines, so
it can misread abbreviations or leave multiple assertions in one compound claim.

Before enabling semantic entailment, evaluate it on labeled examples of real
paraphrases, changed amounts, negation, and missing qualifiers. Measure how often
it incorrectly approves an unsupported claim.
