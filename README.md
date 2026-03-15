# US Monoclonal Antibody Volume & Spend Analysis (2019–2023)

## Purpose

Investment research tool for the bioprocessing consumables sector (primary context: Sartorius Stedim Biotech thesis). Uses US Medicare claims data as the best publicly available proxy for **real-world biologic drug utilisation** — capturing actual patient counts, dosing volumes, and drug spend at the molecule level over time.

**Core analytical question**: Is the structural growth in biologic drug manufacturing volumes — as evidenced by patient counts and dosing volumes in the world's largest market — consistent with a sustained high-single-digit to low-double-digit volume CAGR for consumables demand through 2030+?

---

## Data Sources

| Source | Coverage | Years | Key Fields |
|--------|----------|-------|------------|
| **Medicare Part B Spending by Drug** | IV-administered biologics (infusions in hospital outpatient, physician offices, infusion centres) | 2019–2023 | HCPCS code, total spend, dosage units, claims, beneficiaries |
| **Medicare Part D Spending by Drug** | SC-administered biologics dispensed via pharmacy | 2019–2023 | Brand/generic name, total spend, claims, beneficiaries |
| **Medicaid Drug Spending** | Medicaid population (younger, lower-income) | 2019–2023 | Brand/generic name, total spend, claims |

### API Endpoints (CMS data-api v1)

```
Part B:   https://data.cms.gov/data-api/v1/dataset/76a714ad-3a2c-43ac-b76d-9dadf8f7d890/data
Part D:   https://data.cms.gov/data-api/v1/dataset/7e0b4365-fd63-4a29-8f5e-e0ac9f66a81b/data
Medicaid: https://data.cms.gov/data-api/v1/dataset/be64fce3-e835-4589-b46b-024198e524a6/data
```

All datasets return wide-format JSON (years 2019–2023 as column suffixes, e.g. `Tot_Spndng_2023`). The pipeline melts to long format.

### Why Medicare Part B is the primary source

- Covers ~65 million Medicare beneficiaries (~19% of US population)
- Captures ~60–70% of oncology patients, ~70–80% of AMD patients
- Administered biologics (IV infusions) are billed at the drug-and-dose level using HCPCS J-codes
- Provides actual patient counts (`Tot_Benes`) — the closest available proxy to "units of treatment"

### What is NOT covered

- Part B data begins 2019 in the CMS dashboard API. Earlier years (2012–2018) require the [Part B National Summary Data File](https://www.cms.gov/Research-Statistics-Data-and-Systems/Downloadable-Public-Use-Files/Part-B-National-Summary-Data-File/Overview) (manual download)
- Commercial insurance (~50% of biologic spend) — not publicly available at drug level
- 340B discounts and rebates — CMS data shows gross spend (before rebates)
- Compounded/off-label bevacizumab for AMD coded under J3490/J3590 (generic unclassified codes)

---

## Key Findings (2019–2023)

### Medicare Part B Biologics

| Metric | Value |
|--------|-------|
| Total Medicare Part B biologic spend (2023) | **$33.4B** |
| Total Medicare Part B biologic beneficiaries (2023) | **2.03M** |
| Spend CAGR 2019–2023 | **9.1% p.a.** |
| Beneficiary CAGR 2019–2023 | **4.7% p.a.** (incl. COVID dip) |
| Implied price CAGR | **~4.4% p.a.** |
| Volume-driven share of spend growth | **~115%** (price actually declining in some classes) |

### Top Drugs by Medicare Part B Spend (2023)

| Drug | Disease Area | Spend 2023 | Beneficiaries | YoY Volume |
|------|-------------|-----------|---------------|------------|
| Pembrolizumab (Keytruda) | Oncology/IO | $5.4B | 71,411 | +6.5% |
| Aflibercept (Eylea) | Ophthalmology | $3.1B | 339,144 | -7.8% |
| Denosumab (Prolia/Xgeva) | Bone | $2.2B | 680,070 | +1.0% |
| Daratumumab-hyaluronidase (Darzalex Faspro) | Oncology/Myeloma | $2.1B | 22,480 | +25.5% |
| Nivolumab (Opdivo) | Oncology/IO | $1.9B | 27,383 | +0.5% |
| Faricimab (Vabysmo) | Ophthalmology | $1.3B | 112,159 | +682% (launch) |

### Biosimilar Case Studies (2019–2023)

| Reference Drug | Biosim Entry | Biosim Volume Share (2023) | Reference Vol Loss | Incremental Class Growth |
|---------------|-------------|--------------------------|-------------------|--------------------------|
| Rituximab | 2019 | 56.8% | -67.1% | -23.9% |
| Trastuzumab | 2019 | 73.5% | -79.3% | -21.6% |
| Bevacizumab | 2019 | 79.6% | -77.9% | +8.7% |
| Infliximab | 2019 | 32.5% | -16.9% | **+23.1%** |

**Key insight**: Infliximab shows the pattern most consistent with the investment thesis — biosimilar entry expands total class utilisation as price barriers fall. Bevacizumab also shows modest class volume growth.

### Investment Thesis Validation

> Volume-driven growth dominates. The data shows ~115% of spend growth attributable to volume (patients × doses), with price contributing negatively in aggregate (partly biosimilar effect). This is consistent with Sartorius Stedim's bioprocessing consumables demand being driven by structural patient volume growth rather than price.

---

## Repository Structure

```
fluffy-octo-doodle/
├── src/
│   ├── drug_reference.py       # Master HCPCS J-code to mAb mapping (~80 drugs)
│   ├── cms_fetcher.py          # CMS data-api v1 fetcher + wide-to-long normalisation
│   ├── build_master_dataset.py # Drug enrichment, master dataset assembly
│   ├── analytics.py            # All 7 analytical outputs + supporting analyses
│   └── run_pipeline.py         # Main entry point
├── data/
│   ├── raw/                    # Parquet cache of raw API responses
│   └── processed/              # master_dataset.parquet
├── outputs/
│   ├── charts/                 # 11 × HTML + 11 × PNG charts
│   ├── tables/                 # Formatted summary tables (CSV)
│   ├── csv/                    # Raw analytical outputs (CSV)
│   └── key_findings.md         # Auto-generated key findings
└── requirements.txt
```

---

## Running the Pipeline

```bash
# Install dependencies
pip install -r requirements.txt

# Run full pipeline (fetches live CMS data on first run, uses cache thereafter)
python src/run_pipeline.py

# Use cached data only (no network calls)
python src/run_pipeline.py --no-fetch
```

**First run**: ~30–60s (downloads ~32k records from 3 CMS API endpoints)
**Subsequent runs**: ~15–20s (uses Parquet cache in `data/raw/`)

---

## Outputs

### Charts (`outputs/charts/`)

| File | Description |
|------|-------------|
| `output1_top30_spend.html/png` | Top 30 mAbs by Medicare Part B spend (2023), coloured by disease area |
| `output2_disease_timeseries.html/png` | Annual spend + beneficiaries by disease area (stacked bar) |
| `output3_vol_price_decomp.html/png` | Volume vs price per unit over time for top 20 drugs |
| `output4_biosimilar_cases.html/png` | Reference + biosimilar stacked volumes + blended price for 4 case studies |
| `output5_growth.html/png` | Top 10 fastest-growing by volume and spend CAGR |
| `output5_growth_scatter.html/png` | Vol CAGR vs spend CAGR scatter (biosimilar effect visible below diagonal) |
| `output6_patient_estimates.html/png` | Medicare beneficiaries + US gross-up estimates by disease area |
| `output7_master_timeseries.html/png` | **Master chart**: stacked spend by disease area + beneficiary count overlay |
| `concentration_pareto.html/png` | Pareto curve: cumulative spend concentration |
| `manufacturing_volume.html/png` | Estimated mAb API kg consumed via Medicare Part B |
| `spend_decomposition.html/png` | Laspeyres decomposition: volume vs price contribution to YoY spend growth |

### Data Files (`outputs/csv/`)

| File | Description |
|------|-------------|
| `master_dataset.csv` | Full master dataset (2,020 rows × 20 cols) |
| `disease_area_timeseries.csv` | Annual aggregates by disease area |
| `top30_mabs_raw.csv` | Top 30 drugs with YoY growth rates |
| `growth_analysis.csv` | Full drug-level CAGR analysis |
| `vol_price_decomp.csv` | Per-drug volume/price index time series |
| `patient_estimates_by_disease.csv` | Medicare + US gross-up patient estimates |
| `patient_estimates_total.csv` | Total Medicare biologic patients by year |
| `manufacturing_volume.csv` | Estimated API kg by disease area and year |
| `spend_decomposition.csv` | Aggregate volume vs price decomposition |

---

## HCPCS J-Code Coverage

The `drug_reference.py` module maps ~80 HCPCS codes covering:

- **Oncology**: Checkpoint inhibitors (pembrolizumab, nivolumab, atezolizumab, durvalumab, ipilimumab, cemiplimab), anti-HER2 (trastuzumab + 4 biosimilars, pertuzumab, T-DM1, T-DXd), anti-CD20 (rituximab + 3 biosimilars, obinutuzumab), anti-VEGF (bevacizumab + 2 biosimilars, cetuximab, ramucirumab), anti-CD38/myeloma (daratumumab, isatuximab), ADCs (brentuximab, polatuzumab, inotuzumab)
- **Autoimmune**: Anti-TNF (infliximab + 3 biosimilars, golimumab, adalimumab), IL inhibitors (ustekinumab, vedolizumab, tocilizumab, ixekizumab, risankizumab), abatacept, belimumab
- **Respiratory**: Anti-IL5 (mepolizumab, benralizumab), anti-IgE (omalizumab), anti-TSLP (tezepelumab)
- **Neurology**: Anti-CD20/MS (ocrelizumab, ublituximab), natalizumab, alemtuzumab
- **Ophthalmology**: Anti-VEGF (aflibercept, ranibizumab, brolucizumab, faricimab + biosimilars)
- **Bone**: Denosumab (Prolia + Xgeva), romosozumab
- **Migraine**: Anti-CGRP (erenumab, fremanezumab, galcanezumab, eptinezumab)
- **Cardiology**: Anti-PCSK9 (evolocumab, alirocumab)
- **Part D SC drugs**: Adalimumab + 7 biosimilars, dupilumab, etanercept, secukinumab, ixekizumab, ustekinumab, guselkumab, risankizumab, plus migraine and MS SC mAbs

---

## Methodology Notes

### Medicare-to-US Patient Gross-Up Assumptions

Medicare covers ~19% of the US population but skews older. Disease-specific coverage shares used:

| Disease Area | Medicare Share Estimate | Rationale |
|-------------|------------------------|-----------|
| Oncology | 65% | Cancer incidence heavily weighted 65+ |
| Ophthalmology | 75% | AMD predominantly 65+ |
| Bone | 70% | Osteoporosis mainly 65+ |
| Autoimmune | 35% | RA/IBD/psoriasis skew working-age |
| Respiratory | 15% | Severe asthma predominantly <65 |
| Neurology | 50% | MS mixed age profile |
| Migraine | 20% | Peak incidence 25–55 |
| Cardiology | 55% | Cardiovascular risk 55+ |

These are directional estimates. Use as order-of-magnitude scaling factors only.

### Spend Decomposition

Uses Laspeyres decomposition:
- **Volume effect** = (ΔUnits) × Prev_Price
- **Price effect** = (ΔPrice) × Prev_Units
- **Mix effect** = Residual

The ~115% volume share means volume growth exceeded total spend growth in some years — offset by average price declines (biosimilar competition, mix shift to lower-priced drugs).

### Manufacturing Volume Estimation

Estimated kg of mAb API consumed via Medicare Part B:
> kg_API = Beneficiaries × Standard_Dose_mg_per_patient_year ÷ 1,000,000

Standard dosing assumptions per drug are documented in `drug_reference.py::STANDARD_DOSING_MG_PER_PATIENT_YEAR`. These are based on approved dosing schedules and represent average annual maintenance therapy (not induction).

To gross up to total US API consumption:
> US_total ≈ Medicare_Part_B × (1 / Medicare_share) × (Part_B + Part_D + commercial adjustment)

For most IV oncology/autoimmune biologics, Medicare Part B represents ~30–40% of total US utilisation. Multiply Part B estimates by ~2.5–3× for total US directional estimate.

---

## Limitations

1. **Time series length**: CMS data-api v1 returns 2019–2023 only. Pre-2019 data requires manual download of the [Part B National Summary Data File](https://www.cms.gov/Research-Statistics-Data-and-Systems/Downloadable-Public-Use-Files/Part-B-National-Summary-Data-File/Overview) (available from 2012) or older CMS dashboard exports.

2. **Gross spend**: CMS data shows gross Medicare spend before rebates and discounts. Actual net spend (after manufacturer rebates) is lower, particularly for newer drugs. Manufacturer rebates average 20–50% for Part D but are not disclosed by CMS.

3. **Dosage unit heterogeneity**: HCPCS billing units vary — some codes bill per mg, others per vial, others per injection. The `billing_unit_mg` field in the reference table provides the conversion factor where known.

4. **Beneficiary double-counting**: A patient receiving pembrolizumab + bevacizumab (combination therapy) is counted in both drug rows. Disease-area total patient counts should not be summed across drugs without deduplication.

5. **Part B/D overlap**: Some drugs (e.g. adalimumab, ustekinumab) are administered both IV (Part B) and SC (Part D). The pipeline deduplicates by taking max(Part_B_benes, Part_D_benes) per drug per year, but this may undercount total patients in dual-route drugs.

6. **Nominal dollars**: All spend figures are nominal USD, not inflation-adjusted. Apply CPI deflator for real-terms comparisons.

---

## Further Data Sources to Extend the Analysis

| Source | Use Case | URL |
|--------|----------|-----|
| Part B National Summary Data File | Extend time series to 2012 | https://www.cms.gov/Research-Statistics-Data-and-Systems/Downloadable-Public-Use-Files/Part-B-National-Summary-Data-File/Overview |
| ASP Quarterly Pricing Files | Quarterly price per mg by HCPCS code, 2005–present | https://www.cms.gov/medicare/payment/part-b-drugs/asp-pricing-files |
| FDA Purple Book | Biosimilar approval dates and reference products | https://purplebooksearch.fda.gov/downloads |
| CMS National Health Expenditure Data | Total US drug spending as denominator | https://www.cms.gov/data-research/statistics-trends-and-reports/national-health-expenditure-data |
| IQVIA MIDAS / Symphony Health | Commercial + government total US market data | Subscription required |

---

*Analysis produced for investment research purposes. Data sourced from CMS public use files. Not for clinical use.*
