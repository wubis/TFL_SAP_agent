# Reading budget: development plan

Written on December 17, 2026, before any model run of `traceability/fixed_passages.py`.

## Question

When a system may read only part of the SAP, does the agent's own choice of what to read next beat a fixed choice made by code? With the whole SAP in context the agent and a plain call score the same. This asks about the case where the SAP is too long to send whole.

## What is run

On the three development trials, with `claude-opus-5-5` at effort medium:

1. The agent in retrieved context (`--context retrieved`, 8 first keyword passages, 6 lookups, 2 submissions), two runs.
2. For each agent run, three plain runs of one call per component with no tools:
   - `first 8`: the 8 keyword passages the agent starts from.
   - `same count`: for each component, as many keyword passages as that agent run was shown.
   - `same passages`: for each component, exactly the passages that agent run was shown.

The held-out trials are not touched.

## What counts

The measure is statuses correct of 82, and reference passages found.

- The agent's choice of reading is taken to help when the agent scores at least three labels above `same count` in both pairs.
- The loop is taken to add something beyond the reading when the agent scores at least three labels above `same passages` in both pairs.
- Otherwise the result is that a plain call with the same reading does as well.

Also reported: passages and words each arm read, fixed and broken labels by reference status, quotations not verified, calls, and estimated cost.

## Limits known before the run

The agent may retry a rejected answer once and the plain call may not. The plain call's quotations are checked against the page and the agent's against the passage it cites. Two runs on 82 labels cannot separate differences of a label or two. A result here says nothing about SAPs that are in fact too long, because none of the development SAPs is.

## Estimated cost

About $16 for the two agent runs and about $5 for the six plain runs.
