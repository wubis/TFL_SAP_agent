"""The decision rule every system shares: two recorded findings, and the status code derives from them.

A system does not pick a status. It records whether the component's own claim is established and
whether the SAP provides for the item the claim applies to. `derive_status` turns the pair into one of
the four statuses, so the same findings always give the same status and a reviewer can see which
finding drove it.
"""

CLAIM_FINDINGS = ["established", "partly_established", "not_established", "conflicting", "undetermined"]
APPLIES_TO_FINDINGS = ["established", "not_established", "conflicting", "not_applicable"]
CHECK_FIELDS = ("claim", "claim_finding", "applies_to", "applies_to_finding")
CHECK_PROPERTIES = {
    "claim": {"type": "string", "description": "One sentence: what this component's own label says will be shown."},
    "claim_finding": {"type": "string", "enum": CLAIM_FINDINGS},
    "applies_to": {"type": "string",
                   "description": "The item the claim describes or belongs to in the shell, or 'not applicable'."},
    "applies_to_finding": {"type": "string", "enum": APPLIES_TO_FINDINGS},
}

RUBRIC = """The record gives the output_type of the shell: table, figure, or listing. The SAP's rules for that kind of
output apply to the component, including its general rules about who and what such outputs include.

Decide in two steps and record both. Code turns the two findings into the status.

Step 1, the claim. State what this component's own label says will be shown: one thing, such as a statistic,
a column, a visit, a population, a parameter, an axis, or a footnote rule. Judge only what this label states.
A neighbouring row, a header, and a footnote each have their own record, so do not hold this component
responsible for what they state.

A shell has no values, so an unfilled slot in a label, such as (N=XX) or (units), is the layout and not a
missing detail. Trace what the slot promises, then judge it as any other claim. For a count in a column
header, ask whether the SAP says which population count heads that column. For a unit, ask whether the SAP
names the measure and its units. What the SAP does not say stays a detail without support. A label is an
incomplete specification only when it leaves out something needed to know what will be shown, such as a
statistic row that never names the statistic.

A listing column does not need its own SAP sentence. It needs a passage that covers it, and one passage can
be linked to several columns.
- The listing passage names the variable, or the SAP defines it for that endpoint: established.
- The column is an identifier or layout column, such as subject ID, site, or visit date: it rests on a
  display convention and takes no SAP passage.
- The column shows a derived value, a flag, or population membership that the SAP never mentions: not
  established.
- The SAP specifies the listing but not how that column is derived: partly established.
The last line is for a column whose variable the SAP does provide for. A column whose variable the SAP never
mentions falls under the line before it. A definition the SAP gives for another output or analysis is a
relevant mention: it does not put the variable in this listing.

For a note about how a figure is drawn, ask whether changing it would change the numbers shown or which data
appear. If it would, it is a claim the SAP should support: what is plotted, what the error bars mean, which
population, which visits. If it would not, it is a display convention: colours, line styles, symbols, and
offsets for readability.

Record claim_finding:
- established: a passage prescribes it for this kind of output, specifically or through a general rule that
  covers it. A rule that continuous variables are summarized with n, mean, SD, median, minimum and maximum
  covers a Median row.
- partly_established: a passage prescribes part of what the label states, and a detail the label itself states
  has no support, such as a unit, a time window, or one of two statistics named together.
- not_established: no passage prescribes it. This includes a label that names a measure, visit, or rule the
  SAP never provides for, and a value derived from something the SAP never provides for, such as its change
  from baseline. The same words under a different population, visit, or analysis are a mention, not support.
  Silence is an absence, also when a general rule lists other items and leaves this one out.
- conflicting: a passage prescribes something incompatible with the label for this same output, or two
  applicable passages disagree, or the SAP can be read two ways that give different answers for this
  component. A general rule conflicts with the label when a passage exists, applies to this output, and
  leaves no room for what the label states. A rule that prescribes all, every, or only something leaves no
  room for a label that departs from it. A list that omits an item is silent about that item. Before you
  record a conflict, search for an endpoint-specific exception: if one backs the label, the label is
  established. Cite both sides and state the question. Do not settle it yourself, and do not call it a
  violation.
- undetermined: the lookups ran out before the evidence could settle it, or the page that would settle it
  cannot be read. An absence cannot be claimed from a search that could not be completed.

Step 2, what the claim applies to. Name the item this label describes or belongs to in the shell, using the
context and the surrounding labels. For a statistic row it is the parameter and visit being summarized. For a
visit row it is the parameter. For a column or legend entry it is the analysis shown. When the label itself
names the item, as a population label, a parameter row, a title, or a footnote does, record not_applicable.
Record applies_to_finding:
- established: the SAP provides for that item in this population and analysis.
- not_established: the SAP never provides for it. A general rule does not establish the thing it is applied
  to. A rule for summarizing continuous variables covers a Median row and says nothing about whether the
  parameter above that row is planned.
- conflicting: the SAP prescribes something incompatible for that item. Cite both sides.
- not_applicable.

How the findings become the status:
- conflicting on either finding, or an undetermined claim: needs_review.
- claim not_established: not_found_in_supplied_sap. Evidence must be empty. Say in the rationale what support
  you looked for. This status records an absence. It is not a finding against the shell.
- claim established and the item established or not_applicable: supported.
- anything else: partially_supported. Name what is missing in an open question.

Cite the passages that establish the claim and, where one exists, the passage that provides for the item it
applies to. Do not cite passages that only describe other context. A component that rests only on a supplied
display convention takes claim_finding not_established with the convention ID and no SAP passage. That covers
a listing column that only identifies or locates a record, and figure styling, when a supplied convention's
scope includes them. Apply a display convention only when its scope matches, and never cite a SAP passage for
a convention. Where the SAP itself specifies the detail, judge it by the SAP passage.
"""


def approved(rules):
    """The display conventions that are in force.

    A convention marked `proposed` is waiting for the team's approval. Until it is approved no system is
    given it, no reviewer can record it, and no reference annotation may use it. A convention with no
    status recorded was approved before the field existed.
    """
    return [rule for rule in rules if rule.get("status", "approved") == "approved"]


def conventions_for(rules, constructed):
    """The approved display conventions that can apply to a shell.

    Each convention records `applies_to`. One written for constructed shells is not offered for an
    authentic shell. One without the field is treated as written for constructed shells.
    """
    return [rule for rule in approved(rules) if constructed or rule.get("applies_to") == "all_shells"]


def derive_status(claim_finding, applies_to_finding):
    """The status that follows from the two findings."""
    if claim_finding not in CLAIM_FINDINGS or applies_to_finding not in APPLIES_TO_FINDINGS:
        raise ValueError(f"Unknown findings: {claim_finding!r}, {applies_to_finding!r}")
    if "conflicting" in (claim_finding, applies_to_finding) or claim_finding == "undetermined":
        return "needs_review"
    if claim_finding == "not_established":
        return "not_found_in_supplied_sap"
    if claim_finding == "established" and applies_to_finding in ("established", "not_applicable"):
        return "supported"
    return "partially_supported"


def split_checks(answer):
    """Separate the recorded findings from the rest of an answer and add the derived status.

    Returns (decision, checks). `decision` has the record fields plus `status`. `checks` holds the two
    findings and their statements, for the run trace.
    """
    checks = {key: answer[key] for key in CHECK_FIELDS}
    decision = {key: value for key, value in answer.items() if key not in CHECK_FIELDS}
    decision["status"] = derive_status(checks["claim_finding"], checks["applies_to_finding"])
    return decision, checks
