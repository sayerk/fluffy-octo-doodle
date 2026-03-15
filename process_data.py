"""
Filter SCMD data for target biologics and produce clean, aggregated datasets.

Inputs:
    data/scmd_combined.parquet   — combined raw SCMD data from download_data.py

Outputs (all in outputs/):
    processed/monthly_by_ingredient.parquet
    processed/monthly_by_ingredient.csv
    processed/quarterly_by_ingredient.parquet
    processed/annual_by_ingredient.parquet
"""

import logging
import re
from pathlib import Path

import pandas as pd

from config import (
    BIOSIMILAR_AVAILABLE,
    BIOSIMILAR_ENTRY_DATES,
    BRAND_NAMES,
    DATA_DIR,
    DISEASE_AREA_MAP,
    DRUG_SEARCH_MAP,
    MICROLITRE_DRUGS,
    VMP_UNITS_PER_PATIENT_YEAR,
    OUTPUT_DIR,
)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    datefmt="%H:%M:%S",
)
log = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# helpers
# ---------------------------------------------------------------------------

def assign_ingredient(vmp_name: str) -> str | None:
    """Return the canonical ingredient name for a VMP product name, or None."""
    vmp_lower = vmp_name.lower()
    for ingredient, terms in DRUG_SEARCH_MAP:
        for term in terms:
            if term.lower() in vmp_lower:
                return ingredient
    return None


def load_raw(parquet_path: Path) -> pd.DataFrame:
    log.info("Loading raw data from %s …", parquet_path)
    df = pd.read_parquet(parquet_path)
    log.info("  Raw rows: %d", len(df))
    return df


def filter_biologics(df: pd.DataFrame) -> pd.DataFrame:
    """Add 'ingredient' column; keep only rows matching target drugs."""
    log.info("Assigning ingredient names …")
    df["ingredient"] = df["VMP_PRODUCT_NAME"].map(assign_ingredient)
    before = len(df)
    df = df.dropna(subset=["ingredient"]).copy()
    log.info("  Kept %d / %d rows matching target biologics", len(df), before)
    return df


QTY_COL_CANDIDATES = [
    "TOTAL_QUANTITY_IN_VMP_UNIT",  # normalised name from download_data
    "TOTAL_QUANITY_IN_VMP_UNIT",   # raw typo variant (if loaded directly)
    "TOTAL_QUANTITY",              # older format
]


def normalise_units(df: pd.DataFrame) -> pd.DataFrame:
    """
    Convert MICROLITRE quantities to ML (÷ 1000) for drugs whose intravitreal
    formulations are reported in microlitres, so all liquid quantities end up in ML.
    Leaves VIAL-reported products unchanged.
    """
    micro_mask = (
        df["UNIT_OF_MEASURE_NAME"].str.upper().eq("MICROLITRE")
        & df["ingredient"].isin(MICROLITRE_DRUGS)
    )
    if micro_mask.any():
        df.loc[micro_mask, "TOTAL_QUANTITY_IN_VMP_UNIT"] = (
            df.loc[micro_mask, "TOTAL_QUANTITY_IN_VMP_UNIT"] / 1000
        )
        log.info(
            "Converted %d MICROLITRE rows to ML for ophthalmology drugs",
            micro_mask.sum(),
        )
    return df


def remove_quantity_outliers(df: pd.DataFrame, cap_multiplier: float = 500.0) -> pd.DataFrame:
    """
    Remove individual rows with implausibly large quantity values.

    For each VMP product, compute the 95th-percentile per-org quantity across all months,
    then drop rows where the quantity exceeds cap_multiplier × that 95th percentile.
    This removes obvious data entry errors (e.g. a single NHS trust reporting 500M ml of
    rituximab in one month) without distorting genuine high-usage trusts.
    """
    qty_col = "TOTAL_QUANTITY_IN_VMP_UNIT"
    p95 = (
        df.groupby("VMP_PRODUCT_NAME")[qty_col]
        .quantile(0.95)
        .rename("p95")
    )
    df = df.join(p95, on="VMP_PRODUCT_NAME")
    cap = df["p95"] * cap_multiplier
    before = len(df)
    mask = df[qty_col] <= cap
    removed = (~mask).sum()
    if removed:
        log.warning(
            "Removed %d rows with quantity > %gx p95 for their product (data entry errors)",
            removed, cap_multiplier,
        )
        # Log the worst offenders
        bad = df[~mask][["VMP_PRODUCT_NAME", qty_col, "p95", "YEAR_MONTH"]].head(5)
        log.warning("  Sample outliers:\n%s", bad.to_string())
    df = df[mask].drop(columns=["p95"])
    return df


def clean_numerics(df: pd.DataFrame) -> pd.DataFrame:
    """Coerce quantity and cost columns to numeric; normalise qty column name."""
    # Normalise quantity column
    qty_col = None
    for candidate in QTY_COL_CANDIDATES:
        if candidate in df.columns:
            qty_col = candidate
            break
    if qty_col is None:
        log.warning("No quantity column found. Available: %s", list(df.columns))
        df["TOTAL_QUANTITY_IN_VMP_UNIT"] = 0.0
        qty_col = "TOTAL_QUANTITY_IN_VMP_UNIT"
    elif qty_col != "TOTAL_QUANTITY_IN_VMP_UNIT":
        df = df.rename(columns={qty_col: "TOTAL_QUANTITY_IN_VMP_UNIT"})

    df["TOTAL_QUANTITY_IN_VMP_UNIT"] = pd.to_numeric(
        df["TOTAL_QUANTITY_IN_VMP_UNIT"], errors="coerce"
    ).fillna(0)
    df["INDICATIVE_COST"] = pd.to_numeric(df["INDICATIVE_COST"], errors="coerce").fillna(0)
    return df


def add_date_columns(df: pd.DataFrame) -> pd.DataFrame:
    """Ensure period column and derive year, quarter, month columns."""
    if "period" not in df.columns:
        df["period"] = pd.to_datetime(
            df["YEAR_MONTH"].astype(str).str[:6], format="%Y%m", errors="coerce"
        )
    df["year"]    = df["period"].dt.year
    df["quarter"] = df["period"].dt.quarter
    df["month"]   = df["period"].dt.month
    return df


def add_metadata(df: pd.DataFrame) -> pd.DataFrame:
    """Add disease area, brand name, biosimilar flags."""
    df["disease_area"]      = df["ingredient"].map(DISEASE_AREA_MAP).fillna("Other")
    df["brand_name"]        = df["ingredient"].map(BRAND_NAMES).fillna("")
    df["biosimilar_flag"]   = df["ingredient"].map(BIOSIMILAR_AVAILABLE).fillna(False)
    df["biosimilar_entry"]  = df["ingredient"].map(BIOSIMILAR_ENTRY_DATES)
    return df


# ---------------------------------------------------------------------------
# Aggregation
# ---------------------------------------------------------------------------

GROUP_MONTHLY = ["ingredient", "brand_name", "disease_area", "biosimilar_flag",
                 "biosimilar_entry", "year", "quarter", "month", "period"]
GROUP_QUARTERLY = ["ingredient", "brand_name", "disease_area", "biosimilar_flag",
                   "biosimilar_entry", "year", "quarter"]
GROUP_ANNUAL = ["ingredient", "brand_name", "disease_area", "biosimilar_flag",
                "biosimilar_entry", "year"]


def aggregate(df: pd.DataFrame, group_cols: list[str]) -> pd.DataFrame:
    agg = (
        df.groupby(group_cols, dropna=False)
        .agg(
            items=("TOTAL_QUANTITY_IN_VMP_UNIT", "sum"),
            indicative_cost_gbp=("INDICATIVE_COST", "sum"),
        )
        .reset_index()
    )
    agg["cost_per_item"] = (
        agg["indicative_cost_gbp"] / agg["items"].replace(0, pd.NA)
    ).round(2)
    return agg


def add_patient_estimates(df: pd.DataFrame, period_months: int = 12) -> pd.DataFrame:
    """
    Estimate patients treated per period using VMP units consumed.

    est_patients = (qty_in_period) / (vmp_units_per_patient_year × period_months/12)

    VMP units are ML for most drugs (after normalisation), VIAL for powder drugs.
    Ophthalmic drugs: patients per eye treated × ~1 (most are unilateral AMD).
    All values are approximations — see VMP_UNITS_PER_PATIENT_YEAR in config.py.
    """
    df = df.copy()
    df["vmp_units_per_patient_year"] = df["ingredient"].map(
        VMP_UNITS_PER_PATIENT_YEAR
    ).fillna(12.0)
    scale = period_months / 12.0
    df["est_patients"] = (
        df["items"] / (df["vmp_units_per_patient_year"] * scale)
    ).round(0).astype("Int64")
    return df


# ---------------------------------------------------------------------------
# Growth calculations (annual only)
# ---------------------------------------------------------------------------

def add_yoy_growth(annual: pd.DataFrame) -> pd.DataFrame:
    """Add YoY growth columns for items and cost."""
    annual = annual.sort_values(["ingredient", "year"]).copy()
    annual["items_prev_year"]   = annual.groupby("ingredient")["items"].shift(1)
    annual["cost_prev_year"]    = annual.groupby("ingredient")["indicative_cost_gbp"].shift(1)
    annual["items_yoy_pct"]     = (
        (annual["items"] - annual["items_prev_year"]) / annual["items_prev_year"] * 100
    ).round(1)
    annual["cost_yoy_pct"]      = (
        (annual["indicative_cost_gbp"] - annual["cost_prev_year"]) / annual["cost_prev_year"] * 100
    ).round(1)
    return annual


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def run():
    raw_path = Path(DATA_DIR) / "scmd_combined.parquet"
    if not raw_path.exists():
        log.error("Raw parquet not found: %s — run download_data.py first", raw_path)
        return None, None, None

    out_dir = Path(OUTPUT_DIR) / "processed"
    out_dir.mkdir(parents=True, exist_ok=True)

    df = load_raw(raw_path)
    df = filter_biologics(df)
    df = clean_numerics(df)
    df = normalise_units(df)
    df = remove_quantity_outliers(df)
    df = add_date_columns(df)
    df = add_metadata(df)

    log.info("Date range in data: %s to %s",
             df["period"].min().strftime("%Y-%m"),
             df["period"].max().strftime("%Y-%m"))

    # Monthly
    monthly = aggregate(df, GROUP_MONTHLY)
    monthly = add_patient_estimates(monthly, period_months=1)
    monthly.to_parquet(out_dir / "monthly_by_ingredient.parquet", index=False)
    monthly.to_csv(out_dir / "monthly_by_ingredient.csv", index=False)
    log.info("Monthly: %d rows", len(monthly))

    # Quarterly
    quarterly = aggregate(df, GROUP_QUARTERLY)
    quarterly = add_patient_estimates(quarterly, period_months=3)
    quarterly.to_parquet(out_dir / "quarterly_by_ingredient.parquet", index=False)
    log.info("Quarterly: %d rows", len(quarterly))

    # Annual
    annual = aggregate(df, GROUP_ANNUAL)
    annual = add_yoy_growth(annual)
    annual = add_patient_estimates(annual, period_months=12)
    annual.to_parquet(out_dir / "annual_by_ingredient.parquet", index=False)
    log.info("Annual: %d rows", len(annual))

    return monthly, quarterly, annual


if __name__ == "__main__":
    run()
