# Commitment check: development result

Run on December 17, 2026, as fixed in `development-plan.md`, at the commit in `commit.txt`. Three new runs of the two-pass LLM on the three development trials (`claude-opus-5-5`, effort medium), each then checked by `traceability/commitments.py`, once changing statuses and once with `--flag-only`. The held-out trials were not touched.

## Result

The check fails both conditions of the plan. It is not taken further.

| Run | Two-pass, of 82 | After the check, of 82 | Labels fixed | Labels broken |
| --- | --- | --- | --- | --- |
| 1 | 77 | 71 | 2 | 8 |
| 2 | 77 | 74 | 2 | 5 |
| 3 | 77 | 75 | 2 | 4 |

In every run the check fixed the same two labels, `Control arm (N=)` and `Patient No./Treatment`. They were the only wrong answers among the 37 supported answers of each two-pass run. In every run it also lowered right answers, 17 in all over the three runs. Every broken label has the reference status supported. The checked runs average 73.3 against 77.0.

## Why right answers were lowered

Most of the lowered right answers lost on a commitment about the item the label applies to: the population of a listing, the visit of a statistic row, the time points of a figure. The first call, which sees only the shell, wrote these from the context. The second call then found no SAP passage that prescribes exactly that for exactly this output. The reference answers accept a general rule in such cases.

A rule that lowers only on a commitment of the label itself was computed afterwards from the saved records, with no new calls. Over the six checked files it would have fixed 5 labels and broken 6. It was not planned, and it does not pass either.

## As a flag for the reviewer

| Run | Supported answers | Of them wrong | Flagged | Flagged and wrong |
| --- | --- | --- | --- | --- |
| 1 | 37 | 2 | 9 | 2 |
| 2 | 37 | 2 | 8 | 2 |
| 3 | 37 | 2 | 6 | 1 |

The flag caught 5 of the 6 wrong supported answers, and 18 of its 23 flags were on right answers. These are repeats on the same 82 labels.

## Other counts

No answer of either call was unusable. In the six checked files, four answers were left alone because a quotation was not found on its page. No answer had every commitment missing.

## Cost

Estimated $26.06: $12.25 for the three two-pass runs, $8.91 for the three checks that change statuses, and $4.89 for the three flag-only checks. The plan estimated $16. The check cost more than estimated because each supported answer takes a call with the whole SAP and a long answer.

## Files

`runN/` holds each run's summaries and the comparison of the two-pass run with its checked copy from `benchmark/compare_runs.py`. The run files hold SAP text and are not committed.
