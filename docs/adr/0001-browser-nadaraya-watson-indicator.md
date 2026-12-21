---
id: ADR-0001
title: "Run Nadaraya-Watson as a Browser Built-in"
status: Accepted
date: 2026-12-21
deciders: ["@hajkula-max"]
source_rfc: "../rfcs/0001-nadaraya-watson-rqk-indicator.md"
rfc_pr: "https://github.com/hajkula-max/Opentick/pull/2"
adr_pr: "https://github.com/hajkula-max/Opentick/pull/3"
---

# ADR-0001: Run Nadaraya-Watson as a Browser Built-in

## Context and Problem Statement

RFC-0001 proposes adding one Nadaraya-Watson Rational Quadratic Kernel overlay based on a user-supplied Pine v5 script. Opentick's chart is a static browser terminal with an existing JavaScript indicator engine and timestamp-keyed series, while the project has no Pine runtime. The desired scope is this indicator only, so the architecture should avoid introducing a general scripting language or server execution path.

## Decision Drivers

* **Scope fit:** Deliver one named indicator without adding a reusable Pine importer, parser, or user-code execution surface.
* **Existing integration:** Reuse the browser engine, indicator menu, and `{t, v}` timestamp-series contract.
* **Bounded work:** Keep each calculation limited to loaded bars and validated source-recommended parameter ranges.
* **Deployment simplicity:** Work in the existing generated static HTML and server-embedded terminal without adding a separately hosted worker asset.

## Decision Outcome

Chosen option: **"Implement an independent browser-side built-in indicator"**, because it directly satisfies the one-indicator requirement while fitting existing chart data and deployment paths without executing user-provided source code.

The calculation will be a pure function in `web/engine.js`, exposed through the existing `OT` API. The terminal will expose its settings and render the result as a main-chart overlay from loaded candles. The implementation will independently encode the mathematical behavior; it will not copy Pine source code. It will reproduce the configured source, kernel estimate, smoothing/color rules, and characterized early-history behavior. It will not implement Pine import, alert execution, or server/native calculation.

### Consequences

* **Good:** No general interpreter, dynamic evaluation, new service, database, or worker packaging is needed. Existing browser tests and static build generation can cover the feature.
* **Bad / Accepted Trade-offs:** The algorithm is bespoke to this single indicator; future Pine scripts will need separate decisions and cannot use this implementation as a general importer. Dynamic bullish/bearish segment coloring may require a localized renderer change.
* **Follow-up Guardrails:** Validate input bounds (`h` 3–50, `r` 0.25–25, `x_0` 5–25, `lag` 1–2); characterize the reference loop and missing-history semantics; test finite outputs, boundary inputs, prefix invariance, and color changes; measure worst-case calculation time at the current 1,500-bar input size; regenerate static HTML and verify CI conformance. Do not copy MPL-2.0 Pine source into the implementation; revisit licensing if that constraint changes.

## Options Considered

### 1. Independent Browser Built-in
* **Pros:** Small and bounded; matches existing chart/UI interfaces; browser-only; no user code execution or worker asset deployment.
* **Cons:** Supports only this indicator and requires its own tests and maintenance.

### 2. Extend the Pine-Inspired Parser and Runtime
* **Pros:** Could allow users to import this script and potentially other scripts.
* **Cons / Rejection Reason:** Disproportionate for one indicator; requires function, loop, reassignment, input, and color semantics plus resource-safety guarantees, while still not providing general Pine compatibility.

### 3. Add a Native Server Indicator
* **Pros:** Could share results across browser clients and use the native indicator architecture.
* **Cons / Rejection Reason:** Conflicts with the browser-only scope, requires API and server changes, and would not serve the static browser demo as simply as the existing JavaScript engine.

## References
* Source RFC: [RFC-0001](../rfcs/0001-nadaraya-watson-rqk-indicator.md)
* User-provided behavior reference: Nadaraya-Watson Rational Quadratic Kernel (Non-Repainting), marked MPL-2.0; implementation must remain an independent mathematical reimplementation unless licensing scope is reconsidered.
