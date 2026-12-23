# Commitment check: development plan

Written on December 17, 2026, before any model run of `traceability/commitments.py`.

## What is run

Three new runs of the two-pass LLM on the three development trials, with the settings of the December 1 report (`claude-opus-5-5`, effort medium). The commitment check is then applied to each run, once changing statuses and once with `--flag-only`. The check uses the same model and effort. The held-out trials are not touched.

## What is compared

Each two-pass run is compared with the same run after the check, component by component, with `benchmark/compare_runs.py`. The base run and the checked run share every first answer, so a difference comes from the check alone.

## What counts

The measure is statuses correct of 82. The check is taken further only if both of these hold:

1. Over the three runs it fixes more labels than it breaks, and in no run does it break more than it fixes.
2. The checked runs average at least two labels above the base runs.

Also reported, whatever the outcome: fixed and broken labels by reference status, answers lowered, answers flagged with every commitment missing, answers left alone because a quotation was not found on its page, calls, and estimated cost. For the flag-only run: of the supported answers flagged, how many were wrong, and of the wrong supported answers, how many were flagged.

With 82 paired labels an exact sign test needs six labels fixed and none broken for p below 0.05. Three runs of one system on the same labels are repeats and are reported as a range.

## What happens next

If the two conditions fail, the result is recorded in `docs/v2-experiments.md` and the check is kept as a flag for the reviewer or dropped. If they hold, the same comparison is made on three agent runs. A held-out run is a team decision and is not part of this plan.

## Estimated cost

About $10 for the three two-pass runs and about $6 for the checks.
