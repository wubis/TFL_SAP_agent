"""Checks of an agent entry's step trace after a run, for cases the agent's loop accepts.

The loop in traceability.agent is frozen. It accepts an answer sent in the same model turn as a
lookup, counts submissions between turns, and asks for a search before an absence only once
(docs/known-defects.md). These functions read the steps of a finished entry and name such cases,
so a report can count them and a reviewer can look at them. They change no entry.
"""


def turns(entry):
    """The steps of one agent entry grouped by model call, as lists of step types in the order they happened."""
    grouped = []
    for step in entry["agent"].get("steps", []):
        if step["type"] == "model_call":
            grouped.append([])
        elif grouped:
            grouped[-1].append(step["type"])
    return grouped


def candidates_shown(entry):
    """How many first candidates the model was shown. The rationale's "(N passages)" gives the limit asked for."""
    return len(entry["agent"]["steps"][0]["candidates"])


def turn_flags(entry):
    """Names of the cases found in one agent entry.

    answer_in_the_turn_of_a_lookup: an answer was accepted in the model call that asked for a lookup, so
    the model answered before it was sent what the lookup returned.
    several_answers_in_one_turn: one model call held more than one submission. The submission limit is
    tested between turns and did not apply to them.
    absence_without_a_lookup: from retrieved passages, not found was accepted with no lookup run.
    """
    agent, assessment = entry["agent"], entry["mapping"]["assessment"]
    grouped = turns(entry)
    checks = (
        ("answer_in_the_turn_of_a_lookup", any("lookup" in turn and "answer_accepted" in turn for turn in grouped)),
        ("several_answers_in_one_turn",
         any(sum(step in ("answer_accepted", "answer_rejected") for step in turn) > 1 for turn in grouped)),
        ("absence_without_a_lookup",
         agent["context"] == "retrieved" and not agent["handed_off"] and not agent["lookups"]
         and assessment["status"] == "not_found_in_supplied_sap" and not assessment["convention_ids"]))
    return [name for name, found in checks if found]
