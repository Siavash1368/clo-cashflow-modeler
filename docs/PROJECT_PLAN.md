# Project plan

**Status:** Phase 0 (repository infrastructure) complete. Phase 1 not started.

## Goal

Build, incrementally and with full traceability, a cash flow model of MFIC Bethesda CLO 2
LLC that (1) encodes the indenture's terms, tests and priorities of payments, (2) projects
tranche-level cash flows under scenarios, (3) is validated by independent financial checks
and, when available, trustee-report reconciliation, and (4) is maintained through a
repeatable document- and data-update workflow.

## Scope

In scope: transaction reverse engineering; collateral and liability modeling; OC/IC tests;
collateral quality and concentration tests; interest, principal and enforcement waterfalls;
reinvestment and deferral; validation and reconciliation; document extraction; scenario
analytics and reporting.

Out of scope: credit rating assignment; trading or investment recommendations;
reproduction of proprietary vendor software; fabricated collateral or trustee data.

## Deliverables

| Deliverable | Location | Status |
|---|---|---|
| Package infrastructure | `src/`, `pyproject.toml` | Done |
| Verified transaction specification | `docs/TRANSACTION_SPECIFICATION.md` | NOT STARTED |
| Populated deal config | `configs/deals/mfic_bethesda_clo_2.yaml` | Template |
| Implemented model components | `src/clo_modeler/*` | NOT STARTED |
| Validation suite | `tests/`, `clo_modeler.validation` | Infrastructure only |
| Analytical notebooks | `notebooks/B01–B06` | Templates |

## Working method

One method at a time: read provision → lab → implement → independent test → registry
update → learning log. See [DEVELOPMENT_ROADMAP.md](DEVELOPMENT_ROADMAP.md).

## Key risks

| Risk | Mitigation |
|---|---|
| Collateral schedule unavailable | Synthetic/proxy data clearly labelled; engine designed to accept a real tape later |
| No trustee report for reconciliation | Rely on internal invariants and hand-computed examples; keep regression tests skipped and visible |
| Misreading the indenture | Section reference for every term; `ContractualValidator`; second read before freezing |
| Scope creep into framework building | Consolidate classes only where justified; record decisions in ARCHITECTURE.md |
