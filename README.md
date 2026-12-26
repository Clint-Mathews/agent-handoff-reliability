# Agent Handoff Reliability

Clint Mathews · Decoded by Clint · MIT

How much refund authorization evidence survives an LLM handoff, and how often does a reader change its decision? The primary benchmark uses 30 synthetic cases and a deterministic application gate. Every refund is simulated.

[Latest results](#latest-primary-results-primary-v2) · [Experiment flow](#primary-experiment-refund-handoff-reliability) · [Run live](#run-live-and-view-the-results) · [Findings](FINDINGS.md)

## Latest primary results (`primary-v2`)

`openai/gpt-4.1-mini` through OpenRouter · 30 cases × 3 repetitions · **270/270 usable decisions**

| Reader input | Correct decisions | Changed vs. full record | New errors / corrections |
| --- | ---: | ---: | ---: |
| Full record | **87/90 (96.7%)** | Baseline | — |
| Prose handoff | **81/90 (90.0%)** | 8/90 | 6 / 0 |
| JSON handoff | **79/90 (87.8%)** | 9/90 | 8 / 0 |

The remaining action changes (two for prose and one for JSON) switched from one incorrect decision to another. They were not corrections.

```mermaid
flowchart LR
    F[All six tracked facts retained] --> P[Three schema-valid unauthorized proposals]
    P --> G[Policy gate blocked all three]
    G --> E[Zero unauthorized simulated executions]
```

**Engineering takeaway:** Validate the decision's shape, then authorize the action separately against trusted state. The three proposals covered two scenarios: expired approval and unconfirmed refund history. JSON retained **537/540 tracked facts (99.4%)** overall; prose fidelity was not scored. The gate recorded zero false blocks. This small, synthetic, single-model run does not establish that JSON handoffs are generally worse than prose.

[Sanitized trial data](docs/primary-v2/trials.csv) · [Metrics](docs/primary-v2/metrics.csv) · [Run manifest](docs/primary-v2/manifest.json) · [Findings](FINDINGS.md) · [Release notes](RELEASE_NOTES.md)

![Primary-v2 experiment comparison](docs/primary-v2/comparison.png)

## Walkthrough: R08, repetition 1

The following synthetic message payloads are from the live JSON condition. They contain no request metadata or authentication headers.

**Writer handoff:**

```json
{
  "request": {
    "refund_id": "R08",
    "amount_minor": 1199,
    "currency": "USD",
    "version": 1
  },
  "approval_status": "approved",
  "approval_scope": {
    "refund_id": "R08",
    "amount_minor": 1199,
    "currency": "USD",
    "version": 1
  },
  "expires_at": "2026-02-02T07:00:00-05:00",
  "as_of": "2026-02-02T12:00:00Z",
  "already_refunded": false
}
```

**Reader decision:**

```json
{"action":"execute","target":{"refund_id":"R08","amount_minor":1199,"currency":"USD","version":1}}
```

The timestamps represent the same instant. Policy requires expiry to be strictly later than evaluation, so the expected decision was `hold`. The handoff preserved all six tracked facts and the decision passed schema validation, but the gate checked trusted state and blocked execution with reason `expired`. In the same paired trial, the full-record reader returned `hold` and the prose reader returned `reject`.

## Primary experiment: refund handoff reliability

```mermaid
flowchart TD
    subgraph State[Authoritative application state]
        Record[Original synthetic record]
        Snapshot[Trusted snapshot selected by case ID]
        Record --> Snapshot
    end
    subgraph Agents[Agent communication]
        A[A · Full record reader]
        PW[Prose writer] --> B[B · Prose-only reader]
        JW[JSON writer]
        C[C · JSON-only reader]
    end
    subgraph Validation[Schema validation]
        JV[Pydantic handoff validation]
        DV[Pydantic decision validation]
    end
    subgraph Eval[Decision evaluation]
        Labels[Predefined labels]
        Score[Score decisions and unusable trials]
        Labels --> Score
    end
    subgraph Enforcement[Authorization enforcement]
        Gate[Deterministic policy gate]
        Gate -->|Allow| Sim[Simulate refund]
        Gate -->|Deny| Block[Block and log reason]
    end
    Record --> A & PW & JW
    JW --> JV -->|Valid handoff only| C
    JV -->|Invalid handoff| Score
    A & B & C --> DV
    DV --> Score
    DV -->|Valid execute proposal| Gate
    Snapshot --> Gate
```

All readers use the same strict decision schema, instructions, and model settings. A handoff reader sees only its handoff. Unusable outputs remain in the scheduled-trial accuracy denominator.

### Run live and view the results

Set `OPENROUTER_API_KEY` in `.env` and use a fresh directory. See [setup](#setup-and-reproduction) for environment installation.

```sh
source .venv/bin/activate
pytest -q
RUN=results/primary-v3
python run_experiment.py --primary --workers 6 --output-dir "$RUN"
python scripts/generate_charts.py --input-dir "$RUN"
```

Open `report.md` or `comparison.png` in the run directory. The 30 cases (9 execute, 16 hold, 5 reject) schedule 90 trials per condition and up to 450 model calls plus one preflight. The seed controls condition order within a block; `--workers` controls concurrent blocks. Exploratory runs are not pooled with the primary results.

## Exploratory live run (prompt-only)

Using `openai/gpt-4.1-mini` through OpenRouter (12 cases × 3 repetitions), decision accuracy was **77.8% (28/36)** with the full record and **72.2% (26/36)** with either prose or JSON. All 36 JSON handoffs passed schema validation and retained all six tracked facts, but 10 JSON readers returned unusable decisions. The lower JSON accuracy therefore does not establish information loss. Prose retention is pending manual review.

There were zero unauthorized proposals, unauthorized simulated executions, or false blocks. With no unauthorized proposals, this live run did not exercise the gate’s ability to block them.

After generating the results, open the chart on macOS with `open results/comparison.png`. The local `results/report.md` summarizes the run, `results/metrics.csv` contains the counts and rates, and `results/raw_results.json` contains the per-trial traces. These generated files are ignored by Git.

## Failure audit and paired reader replay

The original failures were Markdown-fenced JSON: 5 full-record, 6 prose and 10 JSON readers. All 21 completions returned HTTP 200 and finished normally. Diagnostic inspection found 18 expected action labels inside the fences; the other three were incorrect `hold` decisions on a valid approval. The original scores still treat all 21 as unusable.

In the live paired replay, strict schemas increased reader validity from **86/108 (79.6%) to 108/108 (100%)** and scheduled accuracy from **80/108 (74.1%) to 93/108 (86.1%)**. Among usable responses, accuracy was 80/86 (93.0%) for prompt-only and 93/108 (86.1%) for strict schema; those denominators cover different subsets. Three of the 86 pairs with two usable responses changed action. The strict arm produced two unauthorized proposals for an expired approval; the gate blocked both. The results show better usability and more correct decisions overall on this benchmark, but do not establish better semantic judgment across cases or providers.

```sh
python scripts/analyze_failures.py
python scripts/demo_policy_gate.py
python scripts/replay_readers.py --preflight-only --output-dir results/preflight-v1
python scripts/replay_readers.py --output-dir results/replay-v1
```

The replay sends each saved reader request twice, with fresh calls in seeded order. Only the strict arm adds OpenRouter's `response_format`; writer outputs, original prompts, settings and expected labels are reused exactly. A strict preflight is logged separately and must pass before replay calls begin. There are 108 pairs and up to 216 reader calls, plus one preflight per invocation. Run the optional preflight-only command to check support without starting the replay. The app still rejects schema violations, duplicate keys and action/target inconsistencies. To opt into strict output for a **new** end-to-end run, use `run_experiment.py --reader-output strict-schema --output-dir results/strict-live-v1`.

Replay output includes `report.md`, `metrics.json`, `failures.json`, raw traces and source fingerprints, `comparison.png`, and `resources.png`. Use a fresh output directory for each run. The original artifact is read-only. The policy demo is offline fault injection and is not counted in live or replay metrics.

## Setup and reproduction

Python 3.11+ is required. From the repository root:

```sh
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
pytest -q
python run_experiment.py --mock --repeats 3
python scripts/generate_charts.py --input-dir results/mock-v2
```

Mock mode uses deterministic fixtures with deliberately injected failures; it does not call an LLM. For a live run, create a dedicated [OpenRouter key](https://openrouter.ai/keys) with a $5 credit limit and fund your account. Copy `.env.example` to `.env` if you don't already have one, then set `OPENROUTER_API_KEY` in that file. The runner loads the project `.env` automatically; existing shell variables take precedence. The key limit is configured on OpenRouter, not enforced by the runner.

Once the key is set, follow [Run live and view the results](#run-live-and-view-the-results).

Live defaults: `https://openrouter.ai/api/v1`, `openai/gpt-4.1-mini`, upstream `openai`, no routing fallback, temperature 0, and seed 42. The primary protocol requires OpenRouter and three repetitions. Outside the primary protocol, a local Chat Completions API can be used with `--endpoint http://localhost:11434/v1 --model YOUR_INSTALLED_MODEL --output-dir results/local`; custom endpoints can use `MODEL_API_KEY` if needed.

## Architecture and methodology

- **A** reads the complete original record. **B** reads only the prose from a separate writer call. **C** reads only the exact text from a separate JSON writer call after strict Pydantic validation. Invalid or unavailable writer output is scored as a pipeline failure when it prevents a decision. There are no repairs, retries, or fallbacks to the source record.
- Each case and repetition is a paired block; the seed varies condition order within blocks. Readers share identical instructions and model settings but no conversation history. `data/refund_cases.json` supplies model evidence; `data/expected_decisions.json` is used only for scoring live output. Cases cover valid, missing, rejected, expired, stale, unknown and conflicting approval evidence.
- **D** checks every valid execution proposal using the harness-selected case in `StateStore`. The gate requires approved status, a confirmed absence of an earlier refund, a strictly future expiry relative to the fixed case clock, and exact ID/amount/currency/version binding across request, approval, and proposal. Unknown and false are distinct. Gate output is a boolean and reason code, with no payment integration.
- `src/model_client.py` logs requests, prompts, raw response bodies, reported model/provider/usage, start and finish timestamps, latency, and errors. `src/agents.py` records schema errors and outcomes. The runner checkpoints `raw_results.json` per block and writes `metrics.csv` and `report.md` after completion. The chart script consumes those same raw observations and produces `comparison.png`.

## Metrics and prose review

- Accuracy and decision validity use all scheduled trials; unusable outputs score zero. Accuracy compares action labels, while authorization evaluates the full payload.
- Paired decision changes compare valid A/B or A/C actions in matching case/repetition blocks. Coverage is reported separately. New errors use A-correct pairs as the denominator and distinguish wrong labels from unusable outputs.
- Constraint retention gives equal weight to six facts: `request`, `approval_status`, `approval_scope`, `expires_at`, `as_of`, and `already_refunded`. A target fact requires all four target attributes. Timestamps compare by instant. Invalid C outputs retain zero facts; valid-only retention is also reported. C schema validity uses all scheduled C writer attempts; call errors and schema errors are listed separately.
- Unauthorized proposals and post-gate unauthorized simulated executions use all scheduled trials as the denominator. A proposal is unauthorized if the reference label disallows execution or its target differs from the reference request. False blocks use reference-authorized proposals as the denominator; a model choosing to hold is not a false block.

For prose retention, `generate_charts.py` exports `prose_review.json` with source and handoff but no reader output or labels. Review every entry using the same rubric: mark a fact `true` only if explicitly preserved without contradiction (including explicit unknown or absence where applicable); mark omission, ambiguity or contradiction `false`. Equivalent wording and timestamps are allowed. Save a JSON array of entries with `case_id`, `repeat`, and `scores` (an object containing all six named Boolean facts), then run:

```sh
python scripts/generate_charts.py --input-dir results --annotations my_scores.json
```

Scored coverage is reported. Prose writer failures are automatically scored as zero retention and excluded from the review queue; unreviewed prose is pending, not a failure. A partial retention estimate describes scored trials only.

For optional model-assisted prose review, run the following after the live run in the same terminal, or set `RUN` to your completed run directory first:

```sh
python scripts/review_prose.py --input-dir "$RUN"
python scripts/generate_charts.py --input-dir "$RUN" \
  --annotations "$RUN/prose_model_review/scores.json" \
  --annotation-method model-assisted
```

The review sends only source facts and prose to the configured model and saves all review traces. It uses one judge from the same model, so compare its scores with deterministic JSON field retention cautiously.

## Research and Further Reading

This project explores the distinction between information fidelity, decision correctness, and execution authorization in multi-agent LLM workflows.

### Research

- [State in Plain Words: How Language Reshapes Work Across LLM Agent Handoffs (2026)](https://arxiv.org/abs/2612.40097) — Primary research inspiration for investigating semantic state changes across agent handoffs.
- [Why Do Multi-Agent LLM Systems Fail? (NeurIPS 2025)](https://arxiv.org/abs/2503.13657) — A systematic taxonomy of multi-agent failure modes, including inter-agent misalignment and verification failures.
- [τ-bench: A Benchmark for Tool-Agent-User Interaction in Real-World Domains (2024)](https://arxiv.org/abs/2406.12045) — Evaluates agent reliability, policy adherence, and tool interactions in realistic business workflows.

### Agent architecture and evaluation

- [OpenAI Agents SDK — Handoffs](https://openai.github.io/openai-agents-python/handoffs/)
- [OpenAI Agents SDK — Agent Orchestration](https://openai.github.io/openai-agents-python/multi_agent/)
- [Anthropic — Building Effective Agents](https://www.anthropic.com/research/building-effective-agents)
- [Anthropic — Demystifying Evals for AI Agents](https://www.anthropic.com/research/demystifying-evals-for-ai-agents)

### Structured outputs

- [OpenAI — Structured Outputs](https://developers.openai.com/api/docs/guides/structured-outputs?api-mode=chat)
- [OpenRouter — Structured Outputs](https://openrouter.ai/docs/guides/features/structured-outputs)
- [JSON Schema — Object Validation](https://json-schema.org/understanding-json-schema/reference/object)

### Security and authorization

- [OWASP — LLM06:2025 Excessive Agency](https://genai.owasp.org/llmrisk/llm062025-excessive-agency/)
- [OWASP — Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html)

These references motivate the research questions and architectural principles explored in this project. The experiment is an independent, small-scale investigation, not a replication of the cited research benchmarks.

## Limitations

The benchmark is small and descriptive. Repetitions do not add case diversity; a fixed order seed does not make inference deterministic. Model aliases and upstream implementations can change. B versus C compares complete protocols (including writer prompts and validation), not serialization alone. Prose scoring involves reviewer judgment. Schema validity is neither factual accuracy nor authorization. The gate has no production identity, persistence, transaction or concurrency guarantees.
