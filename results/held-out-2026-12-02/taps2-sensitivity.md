# Reference-anchor sensitivity

post-hoc evidence sensitivity; not a replacement evaluation.

The recorded anchor affects 2 component-level citations and 2 complete-evidence coverage opportunities.

| System | Original anchors | Conditional exclusion | Original complete evidence | Conditional exclusion | Anchor-only repair bounds |
| --- | --- | --- | --- | --- | --- |
| agent | 102/147 | 102/145 | 45/76 | 45/74 | 102–104 anchors; 45–47 complete components |
| llm_baseline | 96/147 | 96/145 | 39/76 | 39/74 | 96–98 anchors; 39–41 complete components |
| llm_two_pass | 97/147 | 97/145 | 40/76 | 40/74 | 97–99 anchors; 40–42 complete components |

Status counts are unchanged (agent: 73, llm_baseline: 73, llm_two_pass: 74). No model was rerun.

- Exclusion assumes each named anchor is unmatchable in the original run's extracted text and contributed no match.
- Affected components with no alternative evidence group are excluded only from complete-evidence coverage denominators.
- Repair bounds change only the named reference anchors, leaving saved proposals, source passages, statuses and quotation verification unchanged.
- Bounds are possible changes, not achieved improvements. Exact corrected scores require the saved outputs and frozen extraction.
- The official frozen report, reference records, model code and one-run evaluation record are unchanged.
