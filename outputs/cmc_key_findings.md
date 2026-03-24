# CMC Filing Analysis: FDA BLA Supplements for mAb Biologics

## Overview
- **Total CMC-related BLA supplement filings** (2010–2024): 45
- **Unique mAb products with CMC activity**: 31
- **BLA applications covered**: 32
- **Peak year**: 2011 (6 filings)
- **CAGR 2011.0–2024.0**: -8.1% p.a.

## Top 5 Drugs by CMC Filing Activity
  adalimumab                                  5 filings  (class: Anti-TNF)
  denosumab                                   4 filings  (class: RANK-L)
  etanercept                                  3 filings  (class: Anti-TNF)
  ranibizumab                                 3 filings  (class: Anti-VEGF/Ophtho)
  certolizumab pegol                          2 filings  (class: Other)

## CMC Activity by Therapeutic Class (top 4)
  Other                                      14 filings
  Autoimmune – Anti-TNF                       9 filings
  Ophthalmology                               4 filings
  Bone/Metabolic                              4 filings

## Submission Class Code Breakdown (top types)
  MANUF (CMC)                      37  (82.2%)
  S                                 8  (17.8%)

## Sartorius Investment Thesis — CMC Angle
CMC supplement filings represent actual manufacturing events:
- **Prior Approval Supplements (PAS)**: major process changes — new manufacturing
  sites, process scale-up, changes to critical quality attributes. Each PAS
  typically involves qualification batches and validation runs, driving
  bioprocessing consumables demand.
- **Changes Being Effected (CBE-30/CBE-0)**: minor changes notified in advance —
  often reflect continuous manufacturing optimisation (yield improvements,
  raw material substitutions) consistent with commercial-scale intensification.
- Rising CMC filing frequency = more manufacturing sites + more process
  optimisation activity = structural demand for single-use systems, filtration,
  chromatography, and process analytics (all core Sartorius product lines).

- **Correlation with Medicare beneficiary growth** (2019–2024): r = -0.37

## Data Notes
- Source: openFDA drugs@FDA API (`/drug/drugsfda.json`), BLA applications only
- CMC submissions identified by `submission_class_code` containing 'MANUF' or 'CMC'
- Coverage limited to mAb brand names in the existing drug_reference mapping
  (~80 products). Full FDA CMC filing universe is larger.
- `submission_status_date` used as the filing date proxy (not action date)