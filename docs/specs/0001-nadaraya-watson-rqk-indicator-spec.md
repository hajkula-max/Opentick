---
id: SPEC-0001
title: "Nadaraya-Watson Rational Quadratic Kernel Indicator"
status: Draft
author: "@hajkula-max"
source_rfc: "../rfcs/0001-nadaraya-watson-rqk-indicator.md"
related_adrs: ["../adr/0001-browser-nadaraya-watson-indicator.md"]
spec_pr: "#TBD"
milestone: "SPEC-0001: Nadaraya-Watson RQK Indicator"
---

# Tech Spec 0001: Nadaraya-Watson Rational Quadratic Kernel Indicator

## 1. Overview & Scope

* **Objective:** Add one bundled browser-side Nadaraya-Watson Rational Quadratic Kernel overlay to the existing Indicators menu. Reproduce its supported settings, causal output, and per-bar color modes as an independent mathematical implementation; do not execute Pine code.
* **Explicit Non-Goals:** No Pine parser/importer/editor, general script library, alerts, server/native implementation, new API endpoint, oscillator pane, additional plots, worker asset, third-party dependency, or code copied from the MPL-2.0 Pine source.

## 2. System & Sequence Flow

1. On page load, read the indicator's enabled flag and settings from the existing browser-local indicator settings object. Validate each field; replace absent or invalid persisted values with the RFC defaults and bounds.
2. When the indicator is enabled or its settings change, read the currently loaded candles (`t`, `o`, `h`, `l`, `c`, `v`) from terminal state. Derive the selected input series: `open`, `high`, `low`, `close`, `hl2=(h+l)/2`, `hlc3=(h+l+c)/3`, or `ohlc4=(o+h+l+c)/4`.
3. Call the pure engine function `OT.nadarayaWatson(candles, options)`. For each bar, use historical offsets `i=0..x0+1` inclusive and weight `w_i=(1+i²/(2*r*h²))^(-r)`; return the normalized weighted estimate. Do not read future bars. For the optional smooth-color mode, also calculate with bandwidth `h-lag` using the same offsets.
4. Return one point per input candle, keyed by its original timestamp. Use `v:null` when the source history is incomplete or non-finite so the renderer breaks the line rather than joining across a gap. Attach the bullish/bearish color for valid points.
5. Store the output in the browser's existing indicator map/state. Draw it as a main-chart overlay. Include visible valid kernel values in the main price autoscale range; continue to exclude missing points.
6. Persist settings through the existing browser-local settings mechanism. No request is sent to the backend and no server state is changed.

Calculation bounds: at most 1,500 loaded bars, `x0` 5–25, and at most `x0+2` weighted samples per estimate. When smooth colors are enabled, there are at most two estimates per bar. The expected upper bound is `1,500 × 27 × 2 = 81,000` weighted contributions per refresh. Keep the implementation synchronous unless browser measurement disproves the RFC performance assumption.

## 3. Data Model & Schema Changes

No SQL, server schema, API persistence, or migration changes.

Persist this logical object in the existing local indicator settings document:

```json
{
  "enabled": false,
  "source": "close",
  "h": 8,
  "r": 8,
  "x0": 25,
  "smoothColors": false,
  "lag": 2,
  "bullishColor": "#3AFF17",
  "bearishColor": "#FD1707"
}
```

Field constraints:

| Field | Type / allowed values | Default |
| :--- | :--- | :--- |
| `enabled` | boolean | `false` |
| `source` | `open`, `high`, `low`, `close`, `hl2`, `hlc3`, `ohlc4` | `close` |
| `h` | finite number, 3–50 inclusive | `8` |
| `r` | finite number, 0.25–25 inclusive, increments of 0.25 | `8` |
| `x0` | integer, 5–25 inclusive | `25` |
| `smoothColors` | boolean | `false` |
| `lag` | integer, 1–2 inclusive and less than `h` | `2` |
| `bullishColor`, `bearishColor` | `#RRGGBB` | `#3AFF17`, `#FD1707` |

Do not create a separate storage key if the current terminal settings object already namespaces indicator settings. Invalid or stale persisted fields fall back field-by-field to defaults; unrelated indicator preferences must be preserved.

## 4. API & Interface Contracts

No HTTP or server API changes. Add a browser engine function with this contract (JSDoc or equivalent; the codebase is JavaScript):

```js
OT.nadarayaWatson(candles, options) => Array<{
  t: number,                 // original candle timestamp
  v: number | null,          // estimate; null breaks the line
  color?: string             // #RRGGBB for valid values
}>
```

`candles` use the existing compact shape `{t,o,h,l,c,v}`. `options` uses the fields and bounds in Section 3 except `enabled`.

Color rules:

* With `smoothColors=false`, use bullish color when the current valid estimate is strictly greater than the previous valid estimate; otherwise use bearish color, matching the source's rate-of-change branch.
* With `smoothColors=true`, calculate a second estimate using `h-lag`; use bullish color when that estimate is strictly greater than the primary estimate; otherwise use bearish color, matching the source's comparison branch.
* Invalid/missing estimates have `v:null` and no color. They must not be drawn or contribute to autoscaling.

Error behavior:

| Condition | Engine behavior | UI behavior |
| :--- | :--- | :--- |
| Invalid option object, enum, range, or color | Throw `TypeError`/`RangeError` before calculating | Sanitize persisted state to defaults; UI controls prevent out-of-range values |
| Missing/non-finite selected source sample in a required window | Return `v:null` for that bar | Break line at that timestamp; continue calculating later bars when their full window is valid |
| More than 1,500 candles passed | Throw `RangeError` | Terminal passes only the currently loaded (maximum 1,500) candle window |
| Empty candle list | Return `[]` | Draw nothing |

The menu exposes the one indicator as a built-in toggle with settings for source, `h`, `r`, `x0`, smooth colors, lag, and bullish/bearish colors. It is off by default and remains an overlay; alerts and hidden alert-stream output are not exposed.

## 5. Security, Failure Modes & Observability

* **Isolation & Auth:** Runs locally against loaded candle data. No user code, dynamic `eval`, cross-origin fetch, server endpoint, authentication, or new permissions.
* **Retries & Idempotency:** No network retries. Recalculation with the same candles and settings must return identical points and colors. Recompute after candles/settings change; do not mutate input candles.
* **Telemetry:** No production telemetry or logging. Use deterministic tests and a local worst-case timing check at 1,500 candles and maximum settings.
* **Failure handling:** Sanitize invalid local settings; invalid direct engine calls fail before partial output is exposed. Source gaps produce line breaks. A thrown engine error leaves existing chart state intact and surfaces a non-blocking indicator-settings error.
* **Lookahead protection:** The output for a prefix of candles must be identical whether calculated alone or as the prefix of a longer candle array.
* **Licensing:** Reimplement from the mathematical behavior; do not copy source code from the supplied MPL-2.0 Pine script. If implementation changes to copying/adaptation, stop and revisit license obligations before merge.

## 6. Codebase Impact & File Plan

| Order | Action | File Path | Responsibility |
| :--- | :--- | :--- | :--- |
| 1 | `UPDATE` | `web/engine.js` | Implement pure bounded kernel calculation, source derivation, per-point color metadata, validation, and `OT` export. |
| 2 | `UPDATE` | `web/engine.test.mjs` | Add deterministic formula, settings-boundary, missing-history, source-selection, color, and prefix-invariance tests. |
| 3 | `UPDATE` | `web/terminal.src.html` | Add built-in menu/settings, local persistence, timestamp/color mapping, overlay drawing and autoscale integration. Keep existing indicators unchanged. |
| 4 | `UPDATE` | `tools/build_html.py` | Raise the per-part size from 61,000 to 64,000 characters; retain the two-part limit. Do not alter `main.rt` because the output remains within two parts. |
| 5 | `GENERATE` | `docs/index.html`, `crates/server/src/assets/terminal.html`, `crates/server/src/assets/terminal.part-00.html`, `crates/server/src/assets/terminal.part-01.html` | Regenerate static GitHub Pages and embedded server pages with `python3 tools/build_html.py`; do not hand-edit outputs. |

Do not change `crates/indicators`, server APIs, or add a Pine interpreter unless a separate approved spec changes this scope. The approved build-capacity adjustment is limited to `tools/build_html.py`: increase the per-part size from 61,000 to 64,000 characters, retaining the existing two-part limit. The generated page remains below the 128,000-character aggregate capacity and each part remains below the 65,536-character server limit, so `crates/server/src/main.rt` does not change.

## 7. Testing & Rollout Plan

* **Unit & Integration Tests:**
  * Verify the build generator uses 64,000-character parts, still emits exactly two embedded parts for this terminal page, and that neither part exceeds the 65,536-character server limit; verify `main.rt` remains unchanged.
  * Compare output against a separately calculated reference fixture using the exact rational-quadratic formula and inclusive `0..x0+1` offset loop.
  * Verify defaults, minimum/maximum values, invalid settings, each supported source series, and derived series.
  * Verify constant, increasing, decreasing, and gapped inputs; first valid output; all values finite when valid; null values break lines.
  * Verify rate-color and smoothed-color transitions, custom colors, timestamp alignment, and that later candles cannot change an earlier prefix.
  * Verify the 1,500-bar maximum and measure worst-case runtime with smooth colors enabled.
  * Browser smoke-test the Indicators menu, local persistence/reload, overlay visibility, and price autoscale. Run `node web/engine.test.mjs`, `python3 tools/build_html.py`, and the repository CI checks for generated-output consistency and Bazel/Rattle conformance.
* **Feature Flag & Rollback:** No server feature flag. The indicator is available in the menu but disabled by default. Roll back by reverting source and generated HTML changes; no data migration is needed. Preserve unrelated indicator settings.

## 8. Implementation Tracking

* **GitHub Milestone:** Not created; GitHub Issues are disabled on the fork and the user explicitly overrode the issue-tracking gate.
* **Issues:** None, per explicit user override. Implementation remains gated on this Tech Spec PR being merged.
