"""
Build the master dataset from CMS Part B, Part D, and Medicaid data.
Enriches with drug reference metadata, computes indices, and exports to CSV.
"""

import sys
import os
sys.path.insert(0, os.path.dirname(__file__))

import pandas as pd
import numpy as np
from pathlib import Path
from cms_fetcher import fetch_all_sources
from drug_reference import DRUG_REFERENCE, DISEASE_AREA_COLORS
import re

DATA_DIR    = Path(__file__).parent.parent / "data"
RAW_DIR     = DATA_DIR / "raw"
PROC_DIR    = DATA_DIR / "processed"
OUTPUT_DIR  = Path(__file__).parent.parent / "outputs"
CSV_DIR     = OUTPUT_DIR / "csv"
for d in [PROC_DIR, CSV_DIR]:
    d.mkdir(parents=True, exist_ok=True)


# ─── Drug metadata lookup ──────────────────────────────────────────────────────

def _norm(name):
    if not isinstance(name, str):
        return ""
    name = name.lower().strip()
    name = re.sub(r"\s+(iv|sc|injection|infusion|solution)$", "", name)
    return name.rstrip(".,;:")

# Build lookup dicts from reference
REF = pd.DataFrame(DRUG_REFERENCE)
HCPCS_LOOKUP = {}
GENERIC_LOOKUP = {}
BRAND_LOOKUP = {}

for _, row in REF.iterrows():
    if row["hcpcs_code"]:
        HCPCS_LOOKUP[str(row["hcpcs_code"]).upper().strip()] = row.to_dict()
    key = _norm(row["generic_name"])
    if key and key not in GENERIC_LOOKUP:
        GENERIC_LOOKUP[key] = row.to_dict()
    key2 = _norm(row["brand_name"])
    if key2 and key2 not in BRAND_LOOKUP:
        BRAND_LOOKUP[key2] = row.to_dict()

META_COLS = ["generic_name", "brand_name", "disease_area", "drug_class",
             "molecule_type", "biosimilar_flag", "reference_product", "billing_unit_mg", "route"]

MAB_KEYWORDS = re.compile(
    r"(mab|zumab|ximab|mumab|lumab|tumab|numab|imab|cumab|dumab|sumab|pumab|"
    r"cept$|aflibercept|etanercept|abatacept|ranibizumab|bevacizumab|"
    r"cetuximab|panitumumab|pembrolizumab|nivolumab|atezolizumab|"
    r"durvalumab|ipilimumab|cemiplimab|trastuzumab|rituximab|obinutuzumab|"
    r"daratumumab|infliximab|adalimumab|ustekinumab|vedolizumab|tocilizumab|"
    r"ocrelizumab|natalizumab|alemtuzumab|omalizumab|mepolizumab|benralizumab|"
    r"denosumab|evolocumab|alirocumab|erenumab|fremanezumab|galcanezumab|"
    r"eptinezumab|dupilumab|sarilumab|ixekizumab|secukinumab|guselkumab|"
    r"risankizumab|belimumab|golimumab|certolizumab|romosozumab|faricimab|"
    r"brolucizumab|elotuzumab|isatuximab|blinatumomab|polatuzumab|"
    r"tezepelumab|tralokinumab|ublituximab|ofatumumab|dostarlimab|"
    r"avelumab|amivantamab|ramucirumab|pertuzumab|brentuximab|"
    r"inotuzumab|gemtuzumab|mogamulizumab|dinutuximab|necitumumab)",
    re.IGNORECASE,
)


def enrich_row(hcpcs, generic, brand):
    """Return metadata dict for a drug row."""
    # HCPCS first
    if hcpcs and str(hcpcs).upper().strip() in HCPCS_LOOKUP:
        return HCPCS_LOOKUP[str(hcpcs).upper().strip()]
    # Generic name
    key = _norm(str(generic) if generic else "")
    if key in GENERIC_LOOKUP:
        return GENERIC_LOOKUP[key]
    # Base of biosimilar suffix
    base = key.split("-")[0]
    if base in GENERIC_LOOKUP:
        return GENERIC_LOOKUP[base]
    # Brand name
    key2 = _norm(str(brand) if brand else "")
    if key2 in BRAND_LOOKUP:
        return BRAND_LOOKUP[key2]
    first = key2.split()[0] if key2 else ""
    if first in BRAND_LOOKUP:
        return BRAND_LOOKUP[first]
    return {}


def is_biologic(generic, brand, description=""):
    """Return True if any name column matches MAB_KEYWORDS."""
    for val in [generic, brand, description]:
        if isinstance(val, str) and MAB_KEYWORDS.search(val):
            return True
    return False


def enrich_df(df: pd.DataFrame) -> pd.DataFrame:
    """Enrich a normalised CMS dataframe with drug metadata."""
    df = df.copy()
    for col in META_COLS:
        if col not in df.columns:
            df[col] = None

    matched = 0
    for idx, row in df.iterrows():
        meta = enrich_row(
            row.get("hcpcs_code"),
            row.get("generic_name"),
            row.get("brand_name"),
        )
        if meta:
            matched += 1
            for col in ["disease_area", "drug_class", "molecule_type",
                        "biosimilar_flag", "reference_product", "billing_unit_mg", "route"]:
                if col in meta and (pd.isna(df.at[idx, col]) or df.at[idx, col] is None):
                    df.at[idx, col] = meta.get(col)
            # Fill canonical names
            if (pd.isna(df.at[idx, "generic_name"]) or
                    str(df.at[idx, "generic_name"]) in ("nan", "")):
                df.at[idx, "generic_name"] = meta.get("generic_name", "")

    print(f"  Enriched {matched:,} / {len(df):,} rows ({matched/max(len(df),1)*100:.1f}%)")

    # Keep only rows that either matched OR pass the keyword filter
    bio_mask = df["disease_area"].notna()
    keyword_mask = df.apply(
        lambda r: is_biologic(r.get("generic_name"), r.get("brand_name")), axis=1
    )
    return df[bio_mask | keyword_mask].copy()


# ─── Master dataset assembly ───────────────────────────────────────────────────

CANONICAL_COLS = [
    "year", "quarter_label", "generic_name", "brand_name", "hcpcs_code", "source",
    "disease_area", "drug_class", "molecule_type", "biosimilar_flag",
    "reference_product", "route", "billing_unit_mg",
    "total_spending_usd", "total_dosage_units", "total_claims",
    "total_beneficiaries", "avg_cost_per_dosage_unit",
]

# Quarterly sources: tag rows as annual-equivalent or partial year
QUARTERLY_SOURCES = {"quarterly_part_b", "quarterly_part_d"}

# For 2025 Q1-Q2 (half-year), annualise by ×2 to make comparable
PARTIAL_YEAR_SCALE = {
    "Q1-Q2": 2.0,
    "Q1":    4.0,
    "Q1-Q3": 4/3,
}


def build_master(raw: dict) -> pd.DataFrame:
    """Build and return the master dataset from raw CMS sources."""
    dfs = []

    # Process annual sources first, then quarterly (which provide 2024–2025)
    for src_key in ["part_b", "part_d", "medicaid",
                    "quarterly_part_b", "quarterly_part_d"]:
        if src_key not in raw:
            continue
        df = raw[src_key]
        print(f"\n--- Processing {src_key} ({len(df):,} rows) ---")

        # For quarterly sources: deduplicate by keeping Q1-Q4 (full-year) rows
        # and separately handle partial years (e.g. 2025 Q1-Q2)
        if src_key in QUARTERLY_SOURCES and "quarter_label" in df.columns:
            # Full-year rows (Q1-Q4) — treat as annual for that year
            full_year = df[df["quarter_label"] == "Q1-Q4"].copy()
            # Partial-year rows — annualise and flag
            partial   = df[df["quarter_label"] != "Q1-Q4"].copy()

            enriched_parts = []
            if not full_year.empty:
                enriched_parts.append(enrich_df(full_year))

            if not partial.empty:
                for ql, scale in PARTIAL_YEAR_SCALE.items():
                    p = partial[partial["quarter_label"] == ql].copy()
                    if p.empty:
                        continue
                    # Scale spend/claims/benes to annual run-rate equivalent
                    # Note: quarterly datasets do NOT include dosage units
                    for col in ["total_spending_usd", "total_claims", "total_beneficiaries"]:
                        if col in p.columns:
                            p[col] = pd.to_numeric(p[col], errors="coerce") * scale
                    p["quarter_label"] = f"{ql} (annualised ×{scale:.0f})"
                    enriched_parts.append(enrich_df(p))

            if enriched_parts:
                enriched = pd.concat(enriched_parts, ignore_index=True)
                dfs.append(enriched)
        else:
            enriched = enrich_df(df)
            dfs.append(enriched)

    if not dfs:
        return pd.DataFrame(columns=CANONICAL_COLS)

    master = pd.concat(dfs, ignore_index=True)

    # Ensure all canonical columns exist
    for col in CANONICAL_COLS:
        if col not in master.columns:
            master[col] = None

    # Calculate avg_cost_per_dosage_unit where missing
    mask = (master["avg_cost_per_dosage_unit"].isna() &
            master["total_dosage_units"].notna() &
            master["total_spending_usd"].notna() &
            (master["total_dosage_units"] > 0))
    master.loc[mask, "avg_cost_per_dosage_unit"] = (
        master.loc[mask, "total_spending_usd"] / master.loc[mask, "total_dosage_units"]
    )

    # Calculate avg_cost_per_beneficiary
    master["avg_cost_per_beneficiary"] = np.where(
        (master["total_beneficiaries"].notna()) & (master["total_beneficiaries"] > 0),
        master["total_spending_usd"] / master["total_beneficiaries"],
        np.nan,
    )

    master = master[CANONICAL_COLS + ["avg_cost_per_beneficiary"]].copy()

    # Numeric coercion
    for col in ["total_spending_usd", "total_dosage_units", "total_claims",
                "total_beneficiaries", "avg_cost_per_dosage_unit", "avg_cost_per_beneficiary",
                "billing_unit_mg", "year"]:
        if col in master.columns:
            master[col] = pd.to_numeric(master[col], errors="coerce")

    master["year"] = master["year"].astype("Int64")
    master["biosimilar_flag"] = master["biosimilar_flag"].fillna(False).astype(bool)

    # Deduplicate: keep one row per (year, quarter_label, generic_name, source)
    # (There can be multiple brand entries for the same INN in the raw data)
    master = master.sort_values("total_spending_usd", ascending=False)
    master["quarter_label"] = master["quarter_label"].fillna("annual")
    master = master.drop_duplicates(
        subset=["year", "quarter_label", "generic_name", "source", "hcpcs_code"],
        keep="first",
    ).reset_index(drop=True)

    print(f"\nMaster dataset: {len(master):,} rows, years: "
          f"{sorted(master['year'].dropna().unique().tolist())}")
    return master


def compute_indices(master: pd.DataFrame) -> pd.DataFrame:
    """
    For each (generic_name, source) group, compute:
      volume_index, price_index, spending_index (base year = first available)
    """
    df = master.copy()
    df = df.sort_values(["generic_name", "source", "year"])

    for col in ["volume_index", "price_index", "spending_index"]:
        df[col] = np.nan

    groups = df.groupby(["generic_name", "source"])
    for (gname, gsource), grp in groups:
        grp = grp.sort_values("year")

        # Volume index (dosage units)
        vol = grp["total_dosage_units"].dropna()
        if not vol.empty:
            base_vol = vol.iloc[0]
            if base_vol > 0:
                df.loc[grp.index, "volume_index"] = (
                    grp["total_dosage_units"] / base_vol * 100
                )

        # Price index (avg cost per unit)
        price = grp["avg_cost_per_dosage_unit"].dropna()
        if not price.empty:
            base_price = price.iloc[0]
            if base_price > 0:
                df.loc[grp.index, "price_index"] = (
                    grp["avg_cost_per_dosage_unit"] / base_price * 100
                )

        # Spend index
        spend = grp["total_spending_usd"].dropna()
        if not spend.empty:
            base_spend = spend.iloc[0]
            if base_spend > 0:
                df.loc[grp.index, "spending_index"] = (
                    grp["total_spending_usd"] / base_spend * 100
                )

    return df


def build_class_aggregates(master: pd.DataFrame) -> pd.DataFrame:
    """Annual aggregates by (disease_area, drug_class, year, source)."""
    agg = (
        master
        .groupby(["year", "disease_area", "drug_class", "source"], dropna=False)
        .agg(
            total_spending_usd=("total_spending_usd", "sum"),
            total_dosage_units=("total_dosage_units", "sum"),
            total_claims=("total_claims", "sum"),
            total_beneficiaries=("total_beneficiaries", "sum"),
            n_drugs=("generic_name", "nunique"),
        )
        .reset_index()
    )
    return agg


if __name__ == "__main__":
    from cms_fetcher import fetch_all_sources

    print("Fetching CMS data …")
    raw = fetch_all_sources()

    print("\nBuilding master dataset …")
    master = build_master(raw)
    master = compute_indices(master)

    out_path = PROC_DIR / "master_dataset.parquet"
    master.to_parquet(out_path, index=False)
    master.to_csv(CSV_DIR / "master_dataset.csv", index=False)
    print(f"Saved master dataset: {out_path}")

    # Class aggregates
    class_agg = build_class_aggregates(master)
    class_agg.to_csv(CSV_DIR / "disease_area_annual.csv", index=False)
    print(f"Saved disease area aggregates: {len(class_agg)} rows")

    print("\nSample:")
    print(master[["year", "generic_name", "source", "disease_area",
                  "total_spending_usd", "total_beneficiaries",
                  "volume_index", "spending_index"]].head(10).to_string())
