"""
CMS data fetcher for:
  - Medicare Part B Spending by Drug  (2019–2023, wide format via data-api v1)
  - Medicare Part D Spending by Drug  (2019–2023, wide format)
  - Medicaid Drug Spending            (2019–2023, wide format)
  - Medicare Quarterly Part B         (2024 Q1-Q4, 2025 Q1-Q2, long format)
  - Medicare Quarterly Part D         (2024 Q1-Q4, long format)

Annual datasets return wide-format JSON (years as column suffixes).
Quarterly datasets return long-format JSON with a 'Year' field like "2024 (Q1-Q4)".
Both are normalised to the same canonical long schema.
"""

import os
import time
import requests
import pandas as pd
import numpy as np
from pathlib import Path
from typing import Optional

RAW_DIR = Path(__file__).parent.parent / "data" / "raw"
RAW_DIR.mkdir(parents=True, exist_ok=True)

# ─── Correct CMS data-api v1 dataset IDs (discovered March 2026) ──────────────
CMS_DATASET_IDS = {
    # Annual (wide format, 2019–2023)
    "part_b":           "76a714ad-3a2c-43ac-b76d-9dadf8f7d890",
    "part_d":           "7e0b4365-fd63-4a29-8f5e-e0ac9f66a81b",
    "medicaid":         "be64fce3-e835-4589-b46b-024198e524a6",
    # Quarterly (long format, 2024 Q1-Q4 and 2025 Q1-Q2)
    "quarterly_part_b": "bf6a5b3b-31ee-4abb-b1ad-2607a1e7510a",
    "quarterly_part_d": "4ff7c618-4e40-483a-b390-c8a58c94fa15",
}

CMS_API_BASE = "https://data.cms.gov/data-api/v1/dataset/{dataset_id}/data"

SESSION = requests.Session()
SESSION.headers.update({"Accept": "application/json"})

PAGE_SIZE = 5000   # CMS API enforces max 5000 per request


def _fetch_page(url: str, size: int, offset: int,
                max_retries: int = 4) -> Optional[list]:
    """Fetch one page from the CMS data-api with exponential backoff."""
    wait = 2
    params = {"size": size, "offset": offset}
    for attempt in range(max_retries):
        try:
            r = SESSION.get(url, params=params, timeout=120)
            r.raise_for_status()
            return r.json()
        except Exception as e:
            if attempt < max_retries - 1:
                print(f"    Retry {attempt+1}/{max_retries} after {wait}s — {e}")
                time.sleep(wait)
                wait *= 2
            else:
                print(f"    FAILED after {max_retries} attempts: {e}")
                return None


def fetch_cms_wide(source: str) -> pd.DataFrame:
    """
    Fetch all records for a CMS spending dataset.
    Returns a wide-format DataFrame (year columns as suffixes).
    Caches to Parquet.
    """
    dataset_id = CMS_DATASET_IDS[source]
    url        = CMS_API_BASE.format(dataset_id=dataset_id)
    cache      = RAW_DIR / f"{source}_wide.parquet"

    if cache.exists():
        print(f"  [cache] Loading {source} from {cache}")
        return pd.read_parquet(cache)

    all_rows = []
    offset   = 0
    print(f"  Fetching {source} (dataset {dataset_id}) …")
    while True:
        page = _fetch_page(url, PAGE_SIZE, offset)
        if page is None or len(page) == 0:
            break
        all_rows.extend(page)
        print(f"    … {len(all_rows):,} rows")
        if len(page) < PAGE_SIZE:
            break
        offset += PAGE_SIZE

    if not all_rows:
        return pd.DataFrame()

    df = pd.DataFrame(all_rows)
    df.to_parquet(cache, index=False)
    print(f"  Saved {len(df):,} rows to {cache}")
    return df


# ─── Melt wide → long ─────────────────────────────────────────────────────────

def _melt_wide(df: pd.DataFrame, id_cols: list, metric_map: dict) -> pd.DataFrame:
    """
    Melt a wide-format CMS dataframe to long format.

    metric_map: {suffix_pattern → canonical_col_name}
      e.g. {"Tot_Spndng" → "total_spending_usd", "Tot_Benes" → "total_beneficiaries"}
    """
    frames = []
    # Find all years present in columns
    years = sorted(set(
        col.rsplit("_", 1)[-1]
        for col in df.columns
        for prefix in metric_map
        if col.startswith(prefix) and col.rsplit("_", 1)[-1].isdigit()
    ))

    for yr in years:
        row = df[id_cols].copy()
        row["year"] = int(yr)
        for prefix, canonical in metric_map.items():
            col = f"{prefix}_{yr}"
            if col in df.columns:
                row[canonical] = pd.to_numeric(df[col], errors="coerce")
            else:
                row[canonical] = np.nan
        frames.append(row)

    if not frames:
        return pd.DataFrame()

    result = pd.concat(frames, ignore_index=True)
    result["year"] = result["year"].astype("Int64")
    return result


PART_B_METRIC_MAP = {
    "Tot_Spndng":               "total_spending_usd",
    "Tot_Dsg_Unts":             "total_dosage_units",
    "Tot_Clms":                 "total_claims",
    "Tot_Benes":                "total_beneficiaries",
    "Avg_Spndng_Per_Dsg_Unt":   "avg_cost_per_dosage_unit",
    "Avg_Spndng_Per_Bene":      "avg_cost_per_beneficiary",
    "Avg_Spndng_Per_Clm":       "avg_cost_per_claim",
}

PART_D_METRIC_MAP = {
    "Tot_Spndng":                   "total_spending_usd",
    "Tot_Dsg_Unts":                 "total_dosage_units",
    "Tot_Clms":                     "total_claims",
    "Tot_Benes":                    "total_beneficiaries",
    "Avg_Spnd_Per_Dsg_Unt_Wghtd":  "avg_cost_per_dosage_unit",
    "Avg_Spnd_Per_Clm":             "avg_cost_per_claim",
    "Avg_Spnd_Per_Bene":            "avg_cost_per_beneficiary",
}

MEDICAID_METRIC_MAP = {
    "Tot_Spndng":                   "total_spending_usd",
    "Tot_Dsg_Unts":                 "total_dosage_units",
    "Tot_Clms":                     "total_claims",
    "Avg_Spnd_Per_Dsg_Unt_Wghtd":  "avg_cost_per_dosage_unit",
    "Avg_Spnd_Per_Clm":             "avg_cost_per_claim",
}


def normalise_part_b(wide: pd.DataFrame) -> pd.DataFrame:
    id_cols = ["HCPCS_Cd", "HCPCS_Desc", "Brnd_Name", "Gnrc_Name"]
    id_cols = [c for c in id_cols if c in wide.columns]
    df = _melt_wide(wide, id_cols, PART_B_METRIC_MAP)
    df = df.rename(columns={
        "HCPCS_Cd":   "hcpcs_code",
        "HCPCS_Desc": "hcpcs_desc",
        "Brnd_Name":  "brand_name",
        "Gnrc_Name":  "generic_name",
    })
    df["hcpcs_code"] = df["hcpcs_code"].astype(str).str.upper().str.strip()
    df["source"]     = "Part_B"
    return df


def normalise_part_d(wide: pd.DataFrame) -> pd.DataFrame:
    id_cols = ["Brnd_Name", "Gnrc_Name", "Mftr_Name"]
    id_cols = [c for c in id_cols if c in wide.columns]
    df = _melt_wide(wide, id_cols, PART_D_METRIC_MAP)
    df = df.rename(columns={
        "Brnd_Name":  "brand_name",
        "Gnrc_Name":  "generic_name",
        "Mftr_Name":  "manufacturer",
    })
    df["source"] = "Part_D"
    return df


def normalise_medicaid(wide: pd.DataFrame) -> pd.DataFrame:
    id_cols = ["Brnd_Name", "Gnrc_Name", "Mftr_Name"]
    id_cols = [c for c in id_cols if c in wide.columns]
    df = _melt_wide(wide, id_cols, MEDICAID_METRIC_MAP)
    df = df.rename(columns={
        "Brnd_Name": "brand_name",
        "Gnrc_Name": "generic_name",
        "Mftr_Name": "manufacturer",
    })
    df["source"] = "Medicaid"
    return df


def _parse_quarterly_year(year_str: str):
    """
    Parse CMS quarterly Year strings like '2024 (Q1-Q4)' or '2025 (Q1-Q2)'.
    Returns (year_int, quarter_label) e.g. (2024, 'Q1-Q4').
    For annual aggregates (Q1-Q4) returns the integer year only.
    """
    import re
    m = re.match(r"(\d{4})\s*\(([^)]+)\)", str(year_str))
    if m:
        yr  = int(m.group(1))
        qtrs = m.group(2)
        # If covers a full year (Q1-Q4), treat as annual
        return yr, qtrs
    try:
        return int(year_str), None
    except ValueError:
        return None, None


def normalise_quarterly_part_b(df: pd.DataFrame) -> pd.DataFrame:
    """Normalise long-format quarterly Part B data to canonical schema."""
    df = df.copy()
    df.columns = [c.strip() for c in df.columns]

    df = df.rename(columns={
        "HCPCS_Cd":         "hcpcs_code",
        "HCPCS_Desc":       "hcpcs_desc",
        "Brnd_Name":        "brand_name",
        "Gnrc_Name":        "generic_name",
        "Tot_Benes":        "total_beneficiaries",
        "Tot_Clms":         "total_claims",
        "Tot_Spndng":       "total_spending_usd",
        "Avg_Spnd_Per_Bene":"avg_cost_per_beneficiary",
        "Avg_Spnd_Per_Clm": "avg_cost_per_claim",
    })

    parsed = df["Year"].apply(lambda y: pd.Series(_parse_quarterly_year(y),
                                                   index=["year", "quarter_label"]))
    df["year"]          = pd.to_numeric(parsed["year"], errors="coerce").astype("Int64")
    df["quarter_label"] = parsed["quarter_label"]

    for col in ["total_beneficiaries", "total_claims", "total_spending_usd",
                "avg_cost_per_beneficiary", "avg_cost_per_claim"]:
        if col in df.columns:
            df[col] = pd.to_numeric(df[col], errors="coerce")

    if "hcpcs_code" in df.columns:
        df["hcpcs_code"] = df["hcpcs_code"].astype(str).str.upper().str.strip()
    for col in ["generic_name", "brand_name"]:
        if col in df.columns:
            df[col] = df[col].astype(str).str.title().str.strip()

    df["source"] = "Part_B"
    return df.drop(columns=["Year"], errors="ignore")


def normalise_quarterly_part_d(df: pd.DataFrame) -> pd.DataFrame:
    """Normalise long-format quarterly Part D data to canonical schema."""
    df = df.copy()
    df.columns = [c.strip() for c in df.columns]

    df = df.rename(columns={
        "Brnd_Name":        "brand_name",
        "Gnrc_Name":        "generic_name",
        "Mftr_Name":        "manufacturer",
        "Tot_Benes":        "total_beneficiaries",
        "Tot_Clms":         "total_claims",
        "Tot_Spndng":       "total_spending_usd",
        "Avg_Spnd_Per_Bene":"avg_cost_per_beneficiary",
        "Avg_Spnd_Per_Clm": "avg_cost_per_claim",
    })

    parsed = df["Year"].apply(lambda y: pd.Series(_parse_quarterly_year(y),
                                                   index=["year", "quarter_label"]))
    df["year"]          = pd.to_numeric(parsed["year"], errors="coerce").astype("Int64")
    df["quarter_label"] = parsed["quarter_label"]

    for col in ["total_beneficiaries", "total_claims", "total_spending_usd",
                "avg_cost_per_beneficiary", "avg_cost_per_claim"]:
        if col in df.columns:
            df[col] = pd.to_numeric(df[col], errors="coerce")

    for col in ["generic_name", "brand_name"]:
        if col in df.columns:
            df[col] = df[col].astype(str).str.title().str.strip()

    df["source"] = "Part_D"
    return df.drop(columns=["Year"], errors="ignore")


def fetch_all_sources() -> dict:
    """
    Fetch and normalise all CMS spending sources.
    Annual (2019–2023) + quarterly (2024–2025) for Part B and Part D.
    Returns dict of DataFrames keyed by source name.
    """
    results = {}
    LABELS = {
        "part_b":           "Medicare Part B (annual 2019–2023)",
        "part_d":           "Medicare Part D (annual 2019–2023)",
        "medicaid":         "Medicaid (annual 2019–2023)",
        "quarterly_part_b": "Medicare Part B (quarterly 2024–2025)",
        "quarterly_part_d": "Medicare Part D (quarterly 2024)",
    }
    NORMALISERS = {
        "part_b":           normalise_part_b,
        "part_d":           normalise_part_d,
        "medicaid":         normalise_medicaid,
        "quarterly_part_b": normalise_quarterly_part_b,
        "quarterly_part_d": normalise_quarterly_part_d,
    }

    for src, label in LABELS.items():
        print(f"\n=== Fetching {label} ===")
        try:
            wide = fetch_cms_wide(src)
            if wide.empty:
                print(f"  WARNING: No data for {src}")
                continue
            df = NORMALISERS[src](wide)
            if not df.empty:
                years = sorted(df["year"].dropna().unique().tolist())
                print(f"  {label}: {len(df):,} rows, years: {years}")
                results[src] = df
        except Exception as e:
            print(f"  ERROR fetching {src}: {e}")

    return results


if __name__ == "__main__":
    data = fetch_all_sources()
    for src, df in data.items():
        print(f"\n{src}: {df.shape}")
        print(df.dtypes)
        print(df.head(3).to_string())
