---
id: RFC-0001
title: "Nadaraya-Watson Rational Quadratic Kernel Indicator"
status: Accepted
author: "@hajkula-max"
reviewers: ["@hajkula-max"]
created: 2026-12-21
updated: 2026-12-21
rfc_pr: "https://github.com/hajkula-max/Opentick/pull/2"
adrs: ["../adr/0001-browser-nadaraya-watson-indicator.md"]
spec: "../specs/0001-nadaraya-watson-rqk-indicator-spec.md"
---

# RFC-0001: Nadaraya-Watson Rational Quadratic Kernel Indicator

Owners: hajkula-max

## 1. Summary

Add the supplied Nadaraya-Watson Rational Quadratic Kernel indicator as a bundled, browser-side built-in in Opentick's Indicators menu. Implement its calculation directly in the existing JavaScript indicator engine, reproduce its configurable regression-line behavior and per-bar bullish/bearish coloring, and do not add a general Pine Script importer or runtime.

## 2. Motivation & Problem Statement

* **Current Pain Points:** Opentick has no Nadaraya-Watson indicator or Pine Script runtime, so the supplied Pine v5 source cannot be imported and run directly. The requested outcome is this one indicator, not general Pine compatibility.
* **Evidence / Metrics:** The supplied script uses a rational-quadratic kernel estimate with configurable source, bandwidth (`h`), relative weighting (`r`), historical cutoff (`x_0`), smoothing/color controls, and a plotted overlay. The Pine source uses function bodies, loops, compound assignments, array helpers, and alert declarations, none of which are supported by a direct built-in indicator entry.
* **Why Now:** A direct indicator implementation meets the stated need without expanding the Pine language/runtime surface or requiring users to rewrite the script. No external usage or latency metrics are currently available.

## 3. Scope & Non-Goals

### In Scope

* Add a pure browser-side indicator calculation to `web/engine.js`, export it through the existing `OT` API, and return timestamp-keyed points compatible with the current `{t, v}` series contract.
* Add a built-in Indicators-menu entry and settings in `web/terminal.src.html`; display the result as a main-chart overlay using the loaded candles.
* Preserve the supplied script's user-facing settings and defaults: source (`close`), lookback/bandwidth (`h=8`, recommended range 3–50), relative weighting (`r=8`, recommended range 0.25–25), start-regression bar (`x_0=25`, recommended range 5–25), smooth-colors (`false`), lag (`2`, recommended range 1–2), and bullish/bearish colors (`#3AFF17` / `#FD1707`). Use the source's recommended ranges as UI bounds and validate them in the Tech Spec.
* Match the supplied script's causal, trailing calculation: for each output bar, compute the normalized weighted estimate using `w_i = (1 + i² / (2 r h²))^(-r)` over the script's historical offsets, without consulting future bars. Match the exact inclusive loop bound and early-history behavior to the source through characterization tests before implementation.
* Preserve the script's rate-of-change coloring by default and its optional smoothed coloring based on the `h - lag` estimate.
* Add deterministic indicator tests and regenerate the committed static HTML outputs with the existing build process.

### Out of Scope (Non-Goals)

* General Pine Script import, parsing, editing, or user-script persistence.
* Alerts or alert-condition execution, including the script's hidden alert stream.
* Strategy execution, server-side/native indicator API changes, or Rust indicator implementation.
* Additional plots, oscillator panes, or any compatibility guarantee for arbitrary TradingView scripts.

## 4. Proposed Design

### High-Level Architecture

Implement the calculation as a pure function in the existing browser indicator engine. It receives the selected source series and bounded settings, walks backward from each candle to compute the normalized Rational Quadratic Kernel estimate, and returns the existing timestamp/value series shape. It must not evaluate source text or execute user-provided code.

The terminal adds the indicator to its existing built-in menu/state. On selection, it calculates from the candles already loaded by the page, maps values by candle timestamp, and renders the estimate over the main price chart. The default rate-based color and optional smoothed-color mode require preserving bullish/bearish color changes along the line; the implementation should use the smallest renderer change that supports this without altering other indicator rendering. Settings should follow the existing local indicator settings conventions and reject invalid/stale persisted values in favor of safe defaults.

The current page loads up to 1,500 candles. With a bounded historical window, the expected calculation is O(B × W), where B is loaded bars and W is the configured number of offsets. Keep the maximum work bounded and confirm it is negligible in a measured browser test; do not add a Worker unless profiling shows it is needed.

### Security, Isolation & Permissions

* **Data Isolation:** The calculation consumes only the currently loaded chart candle data in the user's browser. It introduces no new network access, remote code, or server state.
* **Permissions & RBAC:** No new permissions or roles; this is a bundled read-only chart indicator. No source code is evaluated dynamically.
* **Resource bounds:** Validate finite numeric settings and positive `r`/`h`; enforce explicit limits for offset count and per-refresh work. Non-finite or unavailable source samples must produce gaps/no point rather than corrupting subsequent chart state.
* **Licensing:** Implement independently from the mathematical behavior; do not copy Pine source code. The supplied Pine reference is marked MPL-2.0 and remains a behavior reference. If implementation later includes copied/adapted code or text, stop and re-evaluate applicable MPL notice/source obligations and compatibility with the repository's MIT licensing before merging.

### Rollout & Migration Strategy

* No data migration or server rollout is required. Add the menu item disabled by default (not selected on existing users' charts) and use existing settings persistence conventions.
* Regenerate `crates/server/src/assets/terminal.html`, `docs/index.html`, and embedded split chunks using `python3 tools/build_html.py` after source changes.
* Roll back by reverting the indicator engine/UI change and regenerated outputs; existing indicators and saved settings remain unaffected.

## 5. Alternatives Considered

| Option | Summary | Pros | Cons | Verdict |
| :--- | :--- | :--- | :--- | :--- |
| **Option A (Proposed)** | Implement this indicator directly as a bounded browser-engine built-in. | Small scope; matches existing browser indicator and chart interfaces; no arbitrary script execution or Pine parser changes. | Requires hand-maintaining this indicator's calculation and UI settings; must verify formula and color behavior against the source. | **Selected** |
| **Option B** | Extend the Pine-inspired parser/runtime to support the constructs used by this script. | Could make this source importable and provide a path to more scripts. | Much larger language/runtime change for one requested indicator; adds loop/function semantics, resource and safety concerns, and still would not imply broad Pine compatibility. | Rejected |
| **Option C** | Add an external Pine interpreter/compiler or run Pine on the server. | Could avoid implementing some language semantics locally. | No suitable existing integration; conflicts with the browser-only goal, adds dependency or service surface, and still raises compatibility, licensing, deployment, and isolation issues. | Rejected |
| **Option D: Do Nothing** | Keep the current indicator list unchanged. | No implementation or regression cost. | Does not provide the one indicator the user requested. | Rejected |

## 6. Risks, Failure Modes & Mitigations

* **Formula mismatch:** A superficially similar kernel implementation may differ from the supplied source's loop bound, initialization, or early-bar behavior. -> **Mitigation:** Characterize the source semantics and add independent golden fixtures, including first-valid-output behavior, before implementation.
* **Repainting/lookahead:** An indexing or update mistake could let future candles alter prior values. -> **Mitigation:** Add prefix-invariance tests: extending a candle fixture must not change already-computed earlier points.
* **Excessive work:** Large user settings or repeated refreshes could make a direct calculation expensive. -> **Mitigation:** Bound settings and offset count; measure worst-case work at the 1,500-bar chart limit and avoid unbounded inputs.
* **Visual mismatch:** Per-bar line colors or autoscaling may not match the expected overlay. -> **Mitigation:** Test color transitions, overlay visibility, and chart y-range behavior in a browser smoke test; keep changes localized to the relevant renderer path.
* **License compliance:** Adapting the supplied MPL-2.0 source may require source-file and notice handling. -> **Mitigation:** Resolve the implementation's provenance and licensing path before coding; preserve notices and update `THIRD_PARTY_NOTICES.md` if required.
* **Rollback Plan:** Revert the feature's source/UI/test changes and generated assets. As no server API or persistent schema changes are proposed, rollback does not require data migration.

## 7. Resolved Decisions

* **Reference loop semantics:** `array.from(src)` has one input element, so the source's inclusive `for i = 0 to _size + x_0` iterates offsets `0..x_0+1`. The trailing estimate must have all required source samples; otherwise it yields a missing value. Golden fixtures must verify this boundary and early-history behavior.
* **Licensing approach:** Independently implement the mathematical behavior without copying Pine source code. Revisit MPL obligations if implementation scope changes to include copied/adapted source.
* **Input bounds:** Use the source's recommended ranges as UI bounds: `h` 3–50, `r` 0.25–25, `x_0` 5–25, and `lag` 1–2. Keep the source defaults. `h - lag` therefore remains positive.
