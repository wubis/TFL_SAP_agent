# Decision: agent framework

Decided on November 28, 2026. The agent stays on the official Anthropic Python SDK (`anthropic`, Messages API with tool use) with the project's own bounded loop in `traceability/agent.py`. No agent framework is added.

## How the candidates were tested

Each candidate was evaluated by a separate reviewer who read the installed package source, rebuilt the agent's loop in that framework, and ran it offline against a stand-in model. No candidate was run against the live API, so request behaviour on the real service is unverified for all of them. Every spike reused the repository's instructions, tools, passage index, and quotation checks, so only the loop differed.

The requirements were the ones this agent already meets: hard limits per component enforced in code, interception of the answer for quotation checks, strict tool schemas, direct access to current Claude API parameters, per-call token accounting for a spending cap, settings that can be frozen, offline tests, step events for the demo, a full audit log, and low install risk.

## Result

| Candidate | Version checked | Fit, 0 to 10 | Spike | What decided it |
| --- | --- | ---: | --- | --- |
| Anthropic SDK, own loop (current) | anthropic 2.8.0 | 8.5 | 99 lines, the existing loop | Meets every requirement today. No new dependency. |
| Anthropic SDK Tool Runner | anthropic 2.8.0 | 5 | 101 lines, identical records on 15 scenarios | Same result for the same code size. Three defaults work against a frozen evaluation: the conversation is held on the server unless `thread=False`, a tool exception is shown to the model instead of stopping the run, and an accepted answer triggers one more paid call unless the loop steps in. |
| LangGraph with langchain-anthropic | langgraph 1.2.24, langchain-anthropic 1.7.13 | 4 | 185 lines, identical on 20 scenarios and on all 82 saved development components | 26 added packages. The default client sends an older API version header. A turn served by a fallback model is re-sent with a wrongly named field. The documented usage field folds cache tokens into input tokens, which would misprice the cap. Its human-review interrupts pause a run, where this project reviews finished run files. |
| PydanticAI | pydantic-ai-slim 2.77.0 | 4 | 174 lines, passed the 11 repository scenarios | Both hard limits had to be counted outside the framework. The loop differs when a submission shares a turn with other calls. Nine small request differences would need a paid re-baseline. A new release ships most days. |
| Claude Agent SDK | claude-agent-sdk 0.2.172 | 2 | Passed 11 scenarios | It drives a 292 MB closed binary that writes the request itself. Strict tool schemas are lost, the harness adds its own prompt text that changes by day and machine, and the full prompt of each call cannot be logged. |
| Managed Agents | documentation only | not scored | not built | Anthropic runs the loop in a hosted container. This agent's tools are in-process lookups, and the project needs to own the loop, the limits, and the quotation check, and to test with a stand-in model. |

The saved development logs show why a framework adds little here: 212 model calls over 82 components, 2.6 per component and at most 6. The loop is short, and its value is in the checks the project wrote.

## Ideas taken from the spikes

These came out of the evaluations and need no framework:

- An `on_event` callback in `trace_component`, so the demo can show a run step by step. Added.
- A replay test that re-runs the loop from saved per-call logs at no API cost.
- An offline test that drives the real SDK client over a mocked transport, beside the lighter stand-in client.
- A guard in the test suite that blocks any real model call.

## When to revisit

Revisit if the agent grows a second model role with its own control flow, or if runs need to pause for a person in the middle of a component. Neither is planned.

A measurement made on November 30, 2026 bears on this record. A general-purpose LLM that makes one call and then the agent's conflict check, with no tools and no loop, scored within one component of the agent on the development trials ([evaluation report, section 5.8](../evaluation-report.md#58-after-the-review-of-the-pull-request)). So on SAPs that fit in the model's context the loop is not shown to add status accuracy, and the choice of framework for the loop matters less than this record assumed. The loop still does three things the two-pass LLM does not: it checks every quotation before an answer is accepted, it hands a component to a reviewer after two failed attempts, and it can search a SAP too long to send whole. Whether those are worth the extra cost is for the held-out run to show.
