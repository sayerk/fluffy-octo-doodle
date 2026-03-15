"""
CMS data fetcher for:
  - Medicare Part B Spending by Drug  (2019–2023, wide format via data-api v1)
  - Medicare Part D Spending by Drug  (2019–2023, wide format)
  - Medicaid Drug Spending            (2019–2023, wide format)

All three datasets are available via the CMS data-api v1 and return wide-format
records where year is encoded as a column suffix (e.g. Tot_Spndng_2023).
The normalise functions melt to long format and apply a canonical schema.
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
    "part_b":   "76a714ad-3a2c-43ac-b76d-9dadf8f7d890",
    "part_d":   "7e0b4365-fd63-4a29-8f5e-e0ac9f66a81b",
    "medicaid": "be64fce3-e835-4589-b46b-024198e524a6",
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


def fetch_all_sources() -> dict:
    """Fetch and normalise all three CMS spending sources. Returns dict of DataFrames."""
    results = {}
    funcs = {
        "part_b":   (fetch_cms_wide, normalise_part_b),
        "part_d":   (fetch_cms_wide, normalise_part_d),
        "medicaid": (fetch_cms_wide, normalise_medicaid),
    }

    for src, (fetcher, normaliser) in funcs.items():
        label = {"part_b": "Medicare Part B", "part_d": "Medicare Part D",
                 "medicaid": "Medicaid"}[src]
        print(f"\n=== Fetching {label} ===")
        try:
            wide = fetcher(src)
            if wide.empty:
                print(f"  WARNING: No data for {src}")
                continue
            df = normaliser(wide)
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
