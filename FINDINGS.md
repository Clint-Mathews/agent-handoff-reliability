# What makes a refund handoff reliable?

**Strongest engineering finding:** An agent can receive all the relevant facts, return a schema-valid decision, and still propose an unauthorized action. Check authorization independently against trusted application state.

## Primary run (`primary-v2`)

`openai/gpt-4.1-mini` via OpenRouter's pinned OpenAI provider, temperature 0, 30 synthetic cases × three repetitions. The same strict decision schema and reader prompt were used in all conditions. All **270 decisions were usable**.

- **Full record:** 87/90 correct (96.7%).
- **Prose handoff:** 81/90 correct (90.0%); 8/90 paired decisions changed, with six new errors, no corrections, and two switches between incorrect actions.
- **JSON handoff:** 79/90 correct (87.8%); 9/90 paired decisions changed, with eight new errors, no corrections, and one switch between incorrect actions.

JSON retained **537/540 tracked facts (99.4%)** by deterministic comparison. Prose fidelity was not scored in this run.

**The failure worth showing:** The JSON arm proposed three unauthorized refunds across two scenarios: two with unconfirmed refund history and one at the expiry boundary. Each handoff preserved **all six tracked facts**. The independent gate blocked all three, with zero unauthorized simulated executions. In the separate offline fault-injection demo, the gate also blocked all five invalid inputs and allowed the valid input.

Median reader latency was about 1.28–1.33 seconds across conditions. Total tokens reported for readers were 36,309 (full record), 33,876 (prose), and 35,290 (JSON). Handoff writers used an additional 28,821 (prose) or 65,641 (JSON) tokens; these counts include the different writer prompts.

The results are descriptive: repeated calls are not independent new scenarios, and this one-model, one-provider run does not establish that one handoff format is generally better.

Public artifacts: [sanitized trials](docs/primary-v2/trials.csv), [metrics](docs/primary-v2/metrics.csv), and [comparison chart](docs/primary-v2/comparison.png). Raw traces remain local.
