# v1.0.0 release notes

- Publishes a 30-case synthetic benchmark comparing full-record, prose-handoff, and JSON-handoff readers under the same strict decision schema.
- Documents the `primary-v2` run with sanitized trial data, metrics, charts, and a provenance manifest. All 270 decisions were usable; accuracy was 87/90, 81/90, and 79/90, respectively.
- Walks through the R08 expiry-boundary trial. Across the run, three unauthorized proposals came from handoffs that preserved all six tracked facts; the application gate blocked all three.
- Adds offline test automation and software citation metadata.

The benchmark is descriptive: it uses repeated trials on 30 synthetic cases with one model and provider. Refund execution is simulated; the gate is a demonstration, not a production authorization layer.
