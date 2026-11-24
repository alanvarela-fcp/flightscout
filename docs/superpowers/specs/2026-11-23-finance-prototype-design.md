# FlightScout Finance — low-fidelity prototype (design)

**Date:** 2026-11-23 · **Status:** short design, built as a throwaway/low-fi prototype · **Scope:** `frontend/prototypes/finance/`

## Intent

A finance analyst evaluating FC Porto – Futebol, SAD opens FlightScout and gets one answer:
*why did earnings change between two seasons, and what happened to cash?* The prototype
exists to validate the **journey and the information design** (overview → bridges → source
detail) before any real data model or backend exists. It is not Phase 5 and does not scaffold
the React app.

## Goals / non-goals / anti-goals

- **Goals:** one clickable journey (overview → earnings + cash bridges → source panel);
  every material driver traceable to a Portuguese accounting label, both reported values,
  the calculation, and the annual-report page/note; reported fact visibly separated from
  analyst interpretation; pt-PT UI with all strings in one dictionary; opens locally with no
  build step.
- **Non-goals:** backend/API, real FC Porto figures, auth, exports, other clubs, other views.
- **Anti-goals:** sample numbers that could be mistaken for audited figures (every screen
  carries a "dados de exemplo" marker); a driver without a source; a chart that hides sign.

## Constraints (from CLAUDE.md / BRIEF §9)

- Product UI in pt-PT, strings in a single i18n dictionary. Code/comments/docs in English.
- Light theme, generous whitespace, one accent colour, Inter-like type, cards, subtle
  shadows — Linear/Notion polish. Navigation = the seven BRIEF views (+ Finanças).
- €0, 100 % local: no CDN dependencies, no network calls.

## Approaches considered

1. **Scaffold the Vite + React frontend now and add a `/financas` route.** Faithful to the
   final stack, but pulls Phase 5 forward, needs `npm install`, and the real app conventions
   do not exist yet to reuse — nothing to inspect.
2. **Static HTML + CSS + vanilla JS under `frontend/prototypes/finance/`** (chosen). Opens by
   double-click or any static server, zero dependencies, hash routing gives a real clickable
   journey and deep links, SVG waterfalls drawn by a few lines of JS. Conventions (nav,
   type, palette, cards, i18n dictionary) are written down here so Phase 5 can inherit them.
3. **Figma/slide mock-up.** Not clickable in the project, cannot grow into components.

Approach 2 fits "local and lightweight, no backend yet" and leaves Phase 5 untouched.

## Design (as built)

- **Routes (hash):** `#/overview` → `#/analysis` → `#/analysis/driver/<id>` (side panel).
- **Overview:** reporting entity, fiscal period + comparative, units; analytical conclusion
  card; KPI comparison (two seasons + Δ), summary P&L table; CTA to the analysis.
- **Analysis:** earnings waterfall (prior-year net result → drivers → current-year net
  result) over a cash bridge (opening cash → flows → closing cash). Material drivers
  (|Δ| ≥ `materiality_threshold`) are clickable bars/rows; immaterial ones are grouped as
  "Outros" whose panel lists the components.
- **Source panel:** accounting label (pt), statement + standard reference, reported values
  for both periods in the reported unit (k€), calculation with inputs, **Facto reportado**
  block (neutral, cites document/page/note) and **Interpretação do analista** block (accent
  tint, author/date/confidence). Never mixes the two.
- **Sample data:** `data.js` exports one `FS_FINANCE_SAMPLE` object with
  `data_status: "sample"`; numbers are internally consistent (P&L foots, cash bridge foots)
  but invented. The object's shape *is* the data contract the real model must supply —
  documented in the prototype README.

## Left to the builder (Phase 5)

Port to React components + Recharts; replace `data.js` with an API response of the same
shape; connect "Finanças" to the real sidebar; add tests for the bridge-footing checks.
