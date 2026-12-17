# Performance Report Guide

Write a report for a finished performance scenario execution, or compare several runs of one scenario, and publish it with `uip tm perf-scenario report generate` or `uip tm perf-scenario report compare`. The commands only fetch data and upload what you write; the structure, numbers and wording come from this guide.

The report rules below are the ones Test Manager's Autopilot follows for the same reports (the Test Manager Performance Testing MCP tools `Generate_Report` and `Generate_Comparison_Report_HTML`), so a report made here and one made from the Test Manager UI look the same. Keep the two in step when either changes.

## Tool to command map

| Autopilot tool | `uip tm perf-scenario` command |
|---|---|
| `Get_Scenario_Executions` | `executions list --project-key <PROJECT_KEY> --scenario-id <SCENARIO_ID> [--execution-type performanceTesting]` |
| `Get_Load_Group_Logs` | `load-groups list --project-key <PROJECT_KEY> --execution-id <EXECUTION_ID>` |
| `Get_Scenario_Execution_Data` | `results get --execution-id <EXECUTION_ID>` |
| `Get_Transaction_Metrics` | `transaction-metrics list --load-group-id <GROUP_EXECUTION_ID> --start-time-ms <FROM_MS> --end-time-ms <TO_MS>` (a time window; see Gather the data) |
| `Get_Http_Errors` | `http-errors list --execution-id <EXECUTION_ID> --load-group-id <GROUP_EXECUTION_ID> --start-time-ms 0 --end-time-ms <DURATION_MS>` |
| `Get_Automation_Errors` | `automation-errors list` (same flags as `http-errors list`) |
| `Generate_Report` | `report generate --execution-id <EXECUTION_ID> --format html\|pdf --report-file <FILE> --project-key <PROJECT_KEY>` |
| `Generate_Comparison_Report_HTML` | `report compare --scenario-id <SCENARIO_ID> --execution-ids <OLDEST> ... <NEWEST> --report-file <FILE> --project-key <PROJECT_KEY>` |

Where the rules below say `content` / `reportHtml`, that is the file you pass to `--report-file`; `projectPrefix` is `--project-key`; the returned `viewUrl` is `Data.ViewUrl`.

## Choose the output

| The user asks for | Do |
|---|---|
| "analyse this run", "show me a report", no file named | Answer in chat. Gather the data the same way and apply the Data rules; do not call `report generate`. |
| an HTML report, a web page, a `.html` | Write HTML (HTML rules), publish with `--format html`. |
| a PDF | Write markdown (PDF rules), publish with `--format pdf`. |
| a comparison of runs ("compare the last 5 runs", "trend across runs") | Write comparison HTML (Comparison rules), publish with `report compare`. |

## Gather the data

You need the execution id and the project key. Take the id from the user or from a run made earlier in the conversation; otherwise ask, or list the scenario's runs with `executions list --scenario-id` and let the user pick. Never pick a run yourself.

1. `executions list`: the run's row gives `Name`, `ScenarioId`, `Status`, `ExecutionStart`/`ExecutionFinished`, `ExecutionType` and `Duration` (ms, the `--end-time-ms` for the reads below). There is no get-by-id: with only an execution id, list the project's runs with `--execution-type` set to the run's type when known (`performanceTesting` for a load test) and match `Id`. Rows come oldest first, so with `--limit 100` a recent run is on the last page: read `Data.Paging.Pages` from the first call and jump to `--offset (Pages-1)*100`.
2. The scenario name (report title): a run is named `<scenario name> - <yyyyMMdd.HHmm>`. Take the part before the last ` - ` and confirm it with `perf-scenario list --project-key <PROJECT_KEY> --search <NAME>` (an exact `Name` match; the row's `ScenarioKey` goes in the execution reference).
3. `load-groups list --project-key <PROJECT_KEY> --execution-id <EXECUTION_ID>`: per group the test case, `SystemUnderTestType`, virtual users, ramp-up/peak/ramp-down minutes, thresholds (`MaximumResponseTimeMilliseconds`, `MaximumErrorRate`), `Status`, `RobotType`. Each row's `Id` is the **group execution id** used by every per-group read and every chart marker. `LoadGroupId` on the same row is the scenario's load-group id: it returns nothing from the reads.
4. `results get --execution-id <EXECUTION_ID> --output json > bundle.json`: per group the time-series (`AggregatedData`), the whole-run per-transaction stats (`AggregatedDataWithTransaction`), `CumulatedValues` and `SloViolationReasons`, plus `ApplicationLogs`. It is hundreds of KB: write it to a file and read it with a few targeted `jq`/script passes, never print it. Per group take the peaks with their `MilliSeconds` and `VUserCount` (VUs, CPU, RAM, response time, `RequestsPerSecond`), RAM first and last (leak check), cumulative counts, and log lines whose level is not information.
5. Per group: `http-errors list` and `automation-errors list`. Add `transaction-metrics list` only when the user asks about a time window (pass that window's `--start-time-ms`/`--end-time-ms`), or when `AggregatedDataWithTransaction` is empty.

Three traps:

- **Group id format.** `results get` keys `ExecutionsData` by the group id **without dashes** (`7b8a6f0f7f57000076790b4a544d4c74`). Chart markers and the reads need the dashed form (`7b8a6f0f-7f57-0000-7679-0b4a544d4c74`): the `Id` from `load-groups list`, or the `ExecutionId` field inside `AggregatedData`. A marker built from the map key renders "Chart unavailable".
- **Whole-run percentiles come from `AggregatedDataWithTransaction`** in `results get`: the same numbers the execution page's Metrics tab and Autopilot's report show. `transaction-metrics list` aggregates differently (its P95/P99 for the same run do not match), so use it only for a time window. The per-interval `P95ResponseTimeMs` values in `AggregatedData` are readings for one interval, never the run's percentiles. Per-transaction stats exist only for API groups; empty for Browser/Desktop means no data, not zero latency.
- **Log times are not the run's clock.** `ApplicationLogs[].CreatedAt` can be hours off the run window (seen 5.5 h). Take times from `executions list` (`ExecutionStart`/`ExecutionFinished`) and offsets from `AggregatedData[].MilliSeconds`; use logs for their messages only.

Map `SystemUnderTestType` before showing it: `api` → API; `windowsApplication` → Desktop; `chrome`, `edge`, `firefox`, `safari`, `opera`, `internetExplorer`, `netscape` → Browser; anything else → Unknown.

## Data rules (all outputs)

- Use ONLY real values from the commands above. NEVER fabricate numbers, URLs, thresholds, counts or timings. Never invent endpoint URLs.
- If NO transaction has a real URL (only generic names like `req1`/`HTTP Request`, common for Browser/Desktop), do NOT render a Host Reference or full-URL table; add a SINGLE line: "Endpoint URLs not reported by the tools for this run (generic transaction names only)." Never repeat "not reported" row by row.
- If `http-errors list` is empty, do NOT invent per-URL errors. If the per-transaction aggregates show `HttpErrorCount > 0`, report those totals and add one line: "URL-level error breakdown unavailable; counts sourced from per-transaction aggregates", without implying the tools are broken.
- Do NOT recompute percentiles from the time-series.
- Round response times to 0-2 dp, percentages to 1-2 dp, counts to whole numbers; give durations as raw ms and human-readable (`985152 ms -> 985,152 ms (approx 16 min 25 sec)`).
- For any unavailable metric write "No data reported".
- Every finding connects data -> impact -> action.
- Before describing a latency spike, report the maximum datapoint's time and the virtual-user count at that moment. Call it ramp-down only if it happened during ramp-down. The same for CPU: when the peak is a start-up sample at 1-2 VUs, say so and also give the peak at full load.
- Throughput: say whether a figure is average or peak. Average req/s = total request count / (`Duration` ms / 1000), exact (205,261 requests in 440,250 ms = 466.24 req/s); a zero or missing duration is "No data reported"; peak = the highest `RequestsPerSecond` interval, prefixed `~`. Readings taken from the per-interval series (peak CPU, RAM range, peak error rate) are prefixed `~` too.
- Memory: RAM that trends up and does not fall back during ramp-down counts as "monotonic growth" for the leak flag even with small dips; give the first, last and peak values with times.
- Status meaning: 500 = backend/server-side failure; 404 = broken link / missing resource / routing; 502 or 504 = gateway / proxy / timeout / overload; a slow HTTP 200 = a successful request that still breaches the response-time SLO.

## HTML rules (`--format html`)

### Document

One self-contained document: `<!DOCTYPE html>`, `<html>`, `<head>` with ONLY an inline `<style>`, `<body>`. Semantic tags (`<h1>`/`<h2>`/`<h3>`, `<table>`, `<ul>`/`<ol>`, `<p>`). It MUST render offline AND inside the CSP-restricted in-app viewer, so: NO `<script>` or JavaScript of ANY kind (tabs switch with CSS only), no external CSS/fonts/images, no remote `src`/`href`, no iframes. In data tables use plain-text status labels and endpoint PATHS only (full URLs go in the InfraOps Host Reference). Keep tables to 4-6 columns; after each metric table add an "Interpretation:" callout (e.g. a light-blue left-border box) in plain English. Emoji are allowed on persona TAB labels but NOT as status indicators inside data tables.

### Persona tabs

First, OUTSIDE the tabs, render a shared header: `<h1>Performance Test Report: <scenario name></h1>`; an overall-result status badge (Passed / Failed / Partially Failed); and a key-stats row (Duration | Total VUs | Groups Passed | Groups Failed | Execution Date).

Then render FOUR tabs the reader clicks to switch between, Program Manager, Developer, InfraOps, QA/Tester, with a CSS-ONLY tab pattern. Emit EXACTLY this skeleton (restyle via CSS, but KEEP this order: the four radio inputs FIRST, then the `<nav>` of labels, then the four panels, all direct children of ONE container, so the `:checked ~ panel` selectors resolve):

```html
<div class="personas">
  <input type="radio" name="persona" id="tab-pm" checked>
  <input type="radio" name="persona" id="tab-dev">
  <input type="radio" name="persona" id="tab-infra">
  <input type="radio" name="persona" id="tab-qa">
  <nav class="persona-nav">
    <label for="tab-pm">Program Manager</label>
    <label for="tab-dev">Developer</label>
    <label for="tab-infra">InfraOps</label>
    <label for="tab-qa">QA / Tester</label>
  </nav>
  <section class="panel" id="panel-pm"> ...PM content... </section>
  <section class="panel" id="panel-dev"> ...Developer content... </section>
  <section class="panel" id="panel-infra"> ...InfraOps content... </section>
  <section class="panel" id="panel-qa"> ...QA/Tester content... </section>
</div>
```

In `<style>` include (restyle freely otherwise): `.personas>input[type=radio]{position:absolute;opacity:0;pointer-events:none}`; `.panel{display:none}`; `#tab-pm:checked~#panel-pm,#tab-dev:checked~#panel-dev,#tab-infra:checked~#panel-infra,#tab-qa:checked~#panel-qa{display:block}`; highlight the active tab with `#tab-pm:checked~.persona-nav label[for="tab-pm"]` (and `-dev`/`-infra`/`-qa`); `cursor:pointer` on labels; ALWAYS `@media print{.panel{display:block!important}}` so a printed copy shows every persona.

Each piece of analysis lives ONCE, inside the panel that needs it. Do NOT also emit a linear full report, and do NOT render the personas as static side-by-side cards.

- **Program Manager** (`panel-pm`, executive, non-technical): release-readiness cards (one per load group Passed/Failed, plus an Overall card and a Re-test Required card); a one-line verdict per group ("Group N - PRODUCTION READY" / "DO NOT RELEASE") citing the one or two numbers that drove it; an SLO Scorecard table (Group | SLO | Limit | Observed | Result); a plain-language "What went wrong" (no jargon); "Recommended next steps" as a short numbered list (who does what). No percentile tables or code-level detail.
- **Developer** (`panel-dev`, code-level): summary cards (total HTTP 5xx, peak error rate, slow-response count, root cause = code vs infrastructure); this group's `responseTime`, `httpErrorRate`, `automationErrorRate`, `throughput` and `virtualUsers` charts (markers, see Charts); HTTP Failures table (Endpoint/Transaction | Status | Count | Error Rate | Total Requests, 4xx/5xx only) + Interpretation; Latency table (Transaction | Avg | P50 | P95 | P99 | Max) + Interpretation on tail latency (P99-vs-Max spread); Slow Successful Responses (slow HTTP 200s: Transaction | Max | P99 | SLO | Impact); prioritized P0/P1/P2 action items, EACH citing a specific observed number; a short "What is working (no action needed)" note.
- **InfraOps** (`panel-infra`): infra-health cards (peak CPU, steady-state CPU, RAM trend, per group); this group's `systemUsage` and `virtualUsers` charts (markers); CPU and RAM analysis citing evidence (value + timing) and whether infrastructure is the primary failure cause; flag monotonic RAM growth as a possible memory-leak signal; prioritized P0/P1/P2 infra actions (soak test, connection-pool sizing, alerting) limited to what the data supports; a Host Reference table (endpoint path -> full URL; full URLs appear here only).
- **QA / Tester** (`panel-qa`, what to retest): retest-scope cards (which groups need a full retest, which do not, soak test yes/no); a retest checklist of pre-conditions and acceptance criteria, EACH citing the previous observed value vs the SLO (`[ ] <action> - <acceptance criterion>`); "What to monitor during the retest"; a soak-test parameters table when a memory/resource trend warrants it; "What does NOT need retesting" with reasons; a Test Execution Reference (scenario/group execution IDs, run window, error-onset timestamp if known).

Always keep all four tabs, even with one load group or little data; write "No data reported" inside a panel that has none.

### Charts (markers only)

Do NOT paste, draw, recompute or fabricate SVG. Charts belong in the Developer and InfraOps panels. Group a load group's charts in a two-up grid: open `<div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(320px,1fr));gap:16px;margin:16px 0">` before them and close `</div>` after. Inside it, one marker per chart EXACTLY as:

```html
<figure style="margin:0"><figcaption>TITLE</figcaption><!--chart:GROUP_EXECUTION_ID:CHART_KEY--></figure>
```

`GROUP_EXECUTION_ID` is the dashed group execution id (see Gather the data); `CHART_KEY` is one of `responseTime`, `virtualUsers`, `httpErrorRate`, `automationErrorRate`, `throughput`, `systemUsage`; `TITLE` is a short label. The service swaps each marker for the real chart when it stores the report and replaces a no-data marker with a short note. The same chart may appear in more than one panel. If the user asked for no charts, emit no markers and no grid.

### HTML checklist

- [ ] The four personas are switchable tabs (only the checked panel visible), not cards and not a linear report.
- [ ] Every SLO breach shows observed value vs limit.
- [ ] Tail latency (P50 vs P99/Max) is explained.
- [ ] Monotonic RAM growth is flagged.
- [ ] HTTP 500s are separate from slow 200s.
- [ ] Retest checklist items have acceptance criteria.
- [ ] Full URLs appear only in the InfraOps Host Reference.
- [ ] No fabricated numbers or invented endpoint URLs.
- [ ] A release-readiness verdict per load group.
- [ ] Every chart marker uses a dashed group execution id; no `<script>`.

## PDF rules (`--format pdf`)

Write the COMPLETE report as markdown. The service renders it as is, so readability is up to you; optimise for a PDF.

- **Readability.** Tables of 4-6 columns, no long paragraphs in cells. After every major metric table a one- or two-sentence "Interpretation:" paragraph. No colours, emojis, icons or symbols for status: plain labels only ("Verdict: Passed", "Result: Partially Failed").
- **Markdown limits (basic renderer).** Use ONLY `#`/`##`/`###` headings, GitHub pipe tables with a `| --- |` separator row, bullet and numbered lists, plain paragraphs. No HTML, emojis, mermaid, very wide tables, deep nesting, or long unbroken strings (full URLs) in main tables. `**bold**` and inline code are stripped. A heading line MUST start with `#`, `##` or `###` and a space. PDFs carry no charts.
- **Structure, in this order.** `# Performance Test Report: <scenario name>`; a line `Overall Result: Passed / Failed / Partially Failed`; a Run Details table (Field | Value) with Project, Started, Finished, Duration, Load Groups, Peak Virtual Users, Execution Type. Then one `##` section per persona, each subsection `###`. Include only items with data; write "No data reported" for an empty section. Do not add a separate generic full report.
  - `## Program Manager`: release-readiness verdict per load group (Production-ready / Not ready / Needs investigation) plus an overall verdict, each citing the one or two numbers that drove it; `### SLO Scorecard` (Group | SLO | Limit | Observed | Result); `### What Went Wrong` in plain language; `### Recommended Next Steps` as a numbered list (who does what). No percentile tables.
  - `## Developer`: `### HTTP Failures` (Endpoint/Transaction | Status | Count | Error Rate | Total Requests, 4xx/5xx only) + Interpretation; `### Latency` (Transaction | Avg | P50 | P95 | P99 | Max) + Interpretation on the P99-vs-Max gap; `### Slow Successful Responses` (Transaction | Max | P99 | SLO | Impact); `### Action Items` P0/P1/P2, each citing an observed number; `### What Is Working`.
  - `## InfraOps`: `### Resource Usage` (peak CPU with timing, steady-state CPU, RAM trend, per group); CPU and RAM analysis with evidence (value + timestamp) and whether infrastructure is the primary failure cause, flagging monotonic RAM growth; `### Infrastructure Actions` P0/P1/P2 limited to what the data supports; `### Host Reference` (endpoint path -> full URL, the only place full URLs appear).
  - `## QA / Tester`: `### Retest Scope`; `### Retest Checklist` citing the previous observed value vs the SLO; `### What to Monitor`; `### Soak Test` parameters when a memory/resource trend warrants it; `### What Does NOT Need Retesting` with reasons; `### Test Execution Reference` (scenario/group execution IDs, run window, error-onset time if known).
- **URLs and errors.** Main tables use endpoint PATHS only (`/test/mixed`). Keep HTTP failures (4xx/5xx) and slow 200s in separate tables.

## Comparison rules (`report compare`)

Only when the user explicitly asks to compare runs. Needs 2 or more finished runs of the same scenario (a run whose scenario was deleted has no scenario id and cannot be compared).

1. Identify the runs with `executions list --scenario-id` ("last N": the N most recent finished runs; an explicit set: exactly those).
2. Gather every run's data (Gather the data, per run) before writing.
3. Write ONE self-contained HTML document (rules below).
4. Publish with `report compare --scenario-id <SCENARIO_ID> --execution-ids <ids, oldest to newest> --report-file <FILE> --project-key <PROJECT_KEY>`.

### Comparison data

Use ONLY real per-run values. If only generic transaction names exist, use them and note "endpoint path not reported by tools". Per-transaction Avg/P50/P95/P99/Max come from each run's `AggregatedDataWithTransaction`; never recompute them. A metric a run does not report -> "No data reported" in that cell; a transaction absent in a run -> "Not present in this run". Compare like-for-like (same transaction / load group). Label any projection (e.g. a capacity ceiling) as an estimate.

**Stored vs derived values.** Report stored values exactly: per-transaction Avg/P50/P95/P99/Max, HTTP/automation error counts and rates, request counts, cumulative totals, SLO thresholds and violation reasons. Derive throughput, peak CPU, RAM range and peak error rate as the Data rules say (average vs peak, `~` on series readings). Honour any aggregation the user asks for (average, a time window, steady state). A missing series -> "No data reported".

### Comparison document

Same document limits as single-run HTML, plus: no `<img>` and no `data:` URIs; after each table a one-line "Interpretation:"; colour may support a signal but never be the only one.

**Shared header, above the tabs:**

- `<h1>Performance Comparison: <scenario name></h1>`.
- A Runs Compared table (Run | Execution Id | Date | Duration | Overall Result), oldest to newest.
- A trend badge (Improved / Regressed / Mixed / Stable) citing the one or two metrics that drove it.
- **Comparability check (always).** If runs differ in SLO thresholds, peak VUs or load shape (ramp/peak/ramp-down), add a prominent note. List each differing setting with its per-run values and impact, and say the verdict is directional, not like-for-like. Set Confidence: High if configs match, Medium/Low if not.
- **Executive summary (always):** verdict; release-ready (Yes/No); root cause in one line; confidence; ONE plain-English business-risk sentence (e.g. "~1 in 7 requests fail under bursts; worst-case latency exceeds 1s").
- **What changed between runs (always):** peak VUs, ramp/peak/ramp-down, response-time SLO, error-rate SLO.

**Five CSS-only tabs:** Overview, Tester, Developer, Operations, Program Manager. Emit EXACTLY this skeleton (radios first, then the nav, then the panels, all direct children of one container):

```html
<div class="personas"><input type="radio" name="persona" id="tab-overview" checked><input type="radio" name="persona" id="tab-tester"><input type="radio" name="persona" id="tab-dev"><input type="radio" name="persona" id="tab-ops"><input type="radio" name="persona" id="tab-pm"><nav class="persona-nav"><label for="tab-overview">Overview</label><label for="tab-tester">Tester</label><label for="tab-dev">Developer</label><label for="tab-ops">Operations</label><label for="tab-pm">Program Manager</label></nav><section class="panel" id="panel-overview"> ... </section><section class="panel" id="panel-tester"> ... </section><section class="panel" id="panel-dev"> ... </section><section class="panel" id="panel-ops"> ... </section><section class="panel" id="panel-pm"> ... </section></div>
```

Style it like the single-run tabs (hidden radios, `.panel{display:none}`, reveal `#tab-overview:checked~#panel-overview` and so on for all five, highlight the active label, `cursor:pointer`, `@media print{.panel{display:block!important}}`). Each analysis lives once.

- **Overview:** a Run Overview table (one COLUMN per run: Started, Duration, Peak VUs, Groups Passed, Groups Failed, Overall Result); Key Findings (3-5 bullets).
- **Tester:** an SLO pass/fail matrix (Check | threshold used per run | each run's result | Pass/Fail); the comparability caveat; a recommended retest with one fixed SLO set, plus a longer ramp when a ramp-up spike appears.
- **Developer:** a per-transaction Latency table (Transaction | per-run P95 and Max | Trend first -> last with direction + magnitude) + Interpretation on tail latency; a Reliability table (error rate/count per run + Trend); a Tail-latency table (Max per run + delta). ONLY IF `http-errors list` returned rows: a status/endpoint breakdown and top failing endpoints; otherwise "URL/status-level breakdown unavailable; using per-transaction aggregates".
- **Operations:** an Infra table (peak CPU, steady-state CPU, RAM range/trend, per run + Trend); Throughput (peak req/s per run + Trend); an efficiency row (peak CPU / peak req/s); a capacity-headroom ESTIMATE (approx req/s at 100% CPU and % above current), labelled an estimate; infra actions.
- **Program Manager:** cards (Verdict, Release-ready, Open P0s, Comparison confidence); a Regressions table in P0/P1/P2 priority (Metric | first run -> last run | impact); an Improvements table; next steps by team, each tied to an observed change.

**Trends.** Every trend states direction and magnitude from the first run to the last ("P95 +18% (regressed)", "error rate -2.1pp (improved)", "stable"). Keep all five tabs even with 2 runs or sparse data.

### Comparison charts

Emit bare markers only: `<!--compare-chart:CHART_KEY-->`, with no group id. The service overlays one line per compared run (legend Run 1..N, oldest to newest). If ANY run lacks the metric, it removes the marker silently, so never caption a marker or note that a chart is missing. Group markers in the same responsive grid as single-run charts. `responseTime`, `throughput`, `httpErrorRate`, `automationErrorRate`, `virtualUsers` go in the Developer panel; `cpu`, `ram` in the Operations panel. Each key at most once.

### Comparison checklist

- [ ] 2 or more runs, oldest to newest, with execution ids.
- [ ] Comparability check shown and confidence set.
- [ ] Executive summary has the business-risk line.
- [ ] Five CSS-only switchable tabs, not a linear report.
- [ ] Every cell is a real value, "No data reported" or "Not present in this run".
- [ ] Every trend states direction and magnitude.
- [ ] Regressions and improvements are separate, each citing numbers.
- [ ] Status/endpoint detail only when `http-errors list` returned it.
- [ ] Capacity figure labelled an estimate.
- [ ] No fabricated numbers/URLs; no `<script>`, `<img>` or `data:`.

## Publish and answer

1. Save the report to a file (ask where if the user has a preference; default the working directory, e.g. `perf-report-<execution name>.html` or `.md`).
2. Run `report generate` / `report compare` with `--project-key`, so `ViewUrl` opens the in-app report page (charts rendered, Download button). Without it you get a raw service URL.
3. Reply with exactly ONE link, the returned `ViewUrl`, labelled `<execution name> report` (or `<scenario name> comparison report`). Do not paste the report body into chat and do not build other links.

An execution holds one HTML and one PDF report. Publishing replaces the existing report of that format, including one generated from the Test Manager UI; say so in your reply when the run already had one. A comparison is stored as a new report each time.
