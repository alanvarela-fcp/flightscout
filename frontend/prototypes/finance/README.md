# FlightScout Finance — low-fidelity prototype

A clickable, static prototype of the **Finanças** area for one user: a finance analyst
evaluating FC Porto – Futebol, SAD. It answers one question: *why did earnings change
between two seasons, and what happened to cash?*

- No build step, no backend, no network. Plain HTML + CSS + vanilla JS.
- **All figures are sample data** (`data.js`, `data_status: "sample"`). They foot
  internally but are invented; every screen says so.
- Product strings are pt-PT and live in one dictionary (`T` in `app.js`), per BRIEF §9.
  Code and comments are in English.
- Design decisions: [docs/superpowers/specs/2026-11-23-finance-prototype-design.md](../../../docs/superpowers/specs/2026-11-23-finance-prototype-design.md).

## Open it

The page uses relative `<script src>` tags, so it needs to be served over HTTP (opening
`index.html` directly from the file system works in some browsers but not all).

From the repository root:

```powershell
python -m http.server 8010 --directory frontend/prototypes/finance
```

then open <http://localhost:8010/>. Inside Claude Code's browser pane the same server is
registered as `finance-prototype` in `.claude/launch.json`.

## The journey

| Step | Route | What the analyst sees |
|---|---|---|
| 1. Financial overview | `#/overview` | Reporting entity, period and comparative, units, source document; the analytical conclusion with caveats; KPI tiles for both seasons with deltas; summary P&L; CTA to the analysis. |
| 2. Earnings and cash analysis | `#/analysis` | Earnings waterfall (prior-year net result → drivers → current-year net result) above a cash bridge (opening cash → flows → closing cash). Each bridge has a footing check and a table view. Material drivers are clickable bars and rows; immaterial ones are grouped as «Outros». |
| 3. Source detail | `#/analysis/driver/<id>` | Side panel with the Portuguese accounting label, both reported values in k€, the calculation with its inputs, the supporting Relatório e Contas pages/notes, and the analyst's interpretation. **Facto reportado** (grey, neutral) and **Interpretação do analista** (green tint, with author/date/confidence/method) are separate blocks and never mixed. |

Keyboard: bars and table rows are focusable; `Enter`/`Space` opens, `Esc` closes.
The browser back button walks the journey backwards. Deep links work.

## Data contract — what the real model must supply

`data.js` exports one object, `window.FS_FINANCE_SAMPLE`. Its shape is the contract for the
future API response. All monetary values are integers in `report.reported_unit`
(here thousands of euros). The UI never stores a derived number it can compute: impacts,
deltas, materiality grouping and footing checks are computed from the fields below.

### Top level

| Field | Type | Meaning |
|---|---|---|
| `data_status` | `"sample" \| "draft" \| "reviewed"` | Rendered as a banner/badge; only `reviewed` should ever drop the warning. |
| `sample_notice_pt` | string | Banner text while not reviewed. |
| `report` | object | Reporting context (below). |
| `conclusion` | object | Analyst's conclusion (below). |
| `kpis[]` | array | Headline comparison tiles (below). |
| `summary_lines[]` | array | Summary income statement rows (below). |
| `earnings_bridge` | object | Prior-year result → drivers → current-year result (below). |
| `cash_bridge` | object | Opening cash → flows → closing cash (below). |

### `report`

| Field | Type | Meaning |
|---|---|---|
| `entity_name`, `entity_short` | string | Legal name and short name of the reporting entity. |
| `entity_descriptor_pt` | string | One-line descriptor (legal form, listing, GAAP). |
| `current_period`, `prior_period` | `{label, start, end}` | Season label (`"2024/25"`) and ISO dates of the fiscal period and its comparative. |
| `reporting_currency` | ISO 4217 | `"EUR"`. |
| `reported_unit` | `{code, label_pt, divisor_to_display}` | Unit the statements are published in; `divisor_to_display` converts to the display unit. |
| `display_unit` | `{code, label_pt, decimals}` | Unit the UI shows (M€, 1 decimal). |
| `materiality_threshold` | integer (reported unit) | Drivers with \|impact\| below it are folded into «Outros». |
| `materiality_basis_pt` | string | How the threshold was set, for the footnote. |
| `source_documents[]` | `{id, title, publisher, published_on, pages, url}` | Documents that `sources[].document_id` point to. `url` may be null. |
| `prepared_by`, `prepared_at` | string, ISO date | Provenance of the analysis. |

### `conclusion`

| Field | Type |
|---|---|
| `headline_pt` | string, one sentence |
| `paragraphs_pt[]` | strings |
| `caveats_pt[]` | strings — places where the analyst's reading departs from the face of the statements |

### `kpis[]`

| Field | Type | Meaning |
|---|---|---|
| `id` | string | Stable key. |
| `label_pt` | string | Tile label. |
| `value_prior`, `value_current` | integer | Signed values in the reported unit. |
| `up_is_good` | boolean | Direction used to colour the delta. |
| `kind` | `"reported" \| "derived"` | Derived tiles get a dashed border and the «Cálculo do analista» chip. |
| `source_ref` | string | Short citation (`"DR, p. 96"`); for derived tiles, `"Cálculo do analista"`. |
| `formula_pt` | string (derived only) | Shown as the chip's tooltip. |

### `summary_lines[]`

| Field | Type | Meaning |
|---|---|---|
| `label_pt` | string | Accounting label as reported. |
| `value_prior`, `value_current` | integer | **As reported, expenses negative.** |
| `level` | `0 \| 1` | Indentation. |
| `subtotal`, `total` | boolean | Row styling. |

### `earnings_bridge`

| Field | Type | Meaning |
|---|---|---|
| `start`, `end` | `{label_pt, short_label_pt, value, source_ref}` | Prior- and current-year net result (signed). |
| `drivers[]` | Driver[] | One per P&L line (or note-level disaggregation) the analyst wants in the bridge. Order = display order. |

### `cash_bridge`

| Field | Type | Meaning |
|---|---|---|
| `opening`, `closing` | `{label_pt, short_label_pt, value, date, source_ref}` | Cash and equivalents at the start and end of the current period. |
| `flows[]` | Driver[] with `nature: "cash_flow"` | One per cash-flow line. Order = display order. |

### `Driver` (used by both bridges)

| Field | Type | Meaning |
|---|---|---|
| `id` | string | Stable key; appears in the URL. |
| `short_label_pt` | string | Axis label (≈ 2 lines of 15 chars). |
| `group` | `"operating" \| "players" \| "financing" \| "tax" \| "other"` | Chip in the panel. |
| `accounting_label_pt` | string | Full Portuguese accounting label (from the statement or note). |
| `statement` | `"DR" \| "DFC" \| "BAL"` | Which primary statement. |
| `statement_line_pt` | string | The face-of-statement line this driver belongs to. |
| `disaggregation_note` | string \| null | Note used when the driver is a note-level split of a statement line. |
| `standard_ref` | string | IFRS/IAS (or SNC) reference. |
| `nature` | `"income" \| "expense" \| "cash_flow"` | Sign convention. |
| `value_prior`, `value_current` | integer | For `income`/`expense`: **reported magnitudes (positive)**. For `cash_flow`: **signed flows** (inflow +). |
| `calculation.formula_pt` | string | Human-readable formula. |
| `calculation.inputs[]` | `{label_pt, value}` | The reported numbers that enter the formula, in the reported unit. |
| `reported_fact_pt` | string | What the report says, in the report's own terms. No opinion. |
| `interpretation` | `{text_pt, author, date, confidence, method_pt}` | The analyst's reading. `confidence` ∈ `"alta" \| "média" \| "baixa"`. |
| `sources[]` | `{document_id, page, note?, table_pt?}` | Where in the annual report each fact is supported. |

Computed by the UI, not supplied:

- `impact_on_profit = (value_current − value_prior) × (nature === "expense" ? −1 : 1)`
- `impact_on_cash = value_current` (for `cash_flow`)
- materiality: `|impact| ≥ report.materiality_threshold`
- footing: `start.value + Σ impacts === end.value` (shown as ✓, or as a warning if the data does not foot)

## Not in this prototype

Backend/API, real FC Porto figures, other clubs or periods, balance sheet, exports,
LLM narrative, the other FlightScout views (shown disabled in the sidebar).
