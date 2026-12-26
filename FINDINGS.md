# What makes a refund handoff reliable?

**Strongest engineering finding:** An agent can receive all the relevant facts, return a schema-valid decision, and still propose an unauthorized action. Check authorization independently against trusted application state.

## Primary run

`openai/gpt-4.1-mini` via OpenRouter's pinned OpenAI provider, temperature 0, 30 synthetic cases × three repetitions. The same strict decision schema and reader prompt were used in all conditions. All **270 decisions were usable**.

- **Full record:** 87/90 correct (96.7%).
- **Prose handoff:** 80/90 correct (88.9%); 7/90 paired decisions changed, all introducing errors relative to the full record.
- **JSON handoff:** 78/90 correct (86.7%); 12/90 paired decisions changed, nine introducing errors and three correcting them.

JSON retained **537/540 tracked facts (99.4%)** by deterministic comparison. Prose scored **523/540 (96.9%)** in a blind same-model review covering all 90 handoffs. The fidelity methods differ; these estimates do not settle which format is better.

**The failure worth showing:** The JSON arm proposed four unauthorized refunds across two scenarios: three with unconfirmed refund history and one at the expiry boundary. Each handoff preserved **all six tracked facts**. The independent gate blocked all four, with zero unauthorized simulated executions. In the separate offline fault-injection demo, the gate also blocked all five invalid inputs and allowed the valid input.

Median reader latency was about 1.28–1.32 seconds across conditions. Total tokens reported for readers were 36,309 (full record), 33,717 (prose), and 35,383 (JSON). Handoff writers used an additional 28,680 (prose) or 65,716 (JSON) tokens; these counts include the different writer prompts.

## Technical Reel script

> Every AI decision in this experiment passed the schema. Some still proposed refunds they weren't authorized to issue. In the JSON handoff arm, four unauthorized proposals came from handoffs that preserved every tracked fact. The application caught all four by checking the original approval and refund state. Validate the output's shape, then authorize the action against trusted state.

Show the three-condition chart, then illustrate one of the unknown-history blocks. Use “30 synthetic cases, three repetitions” on screen. The cases, one model, and one provider give a descriptive result; repeated calls are not independent new scenarios, and this is not evidence that one handoff format is universally better.

Local artifacts: `results/primary-v1/report.md`, `comparison.png`, `handoff-reels.png`, and `raw_results.json` in the same directory.
