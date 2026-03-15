"""
Download SCMD monthly CSV files from the NHSBSA open data portal (CKAN API).

Usage:
    python download_data.py [--start YYYY-MM] [--end YYYY-MM] [--force-refresh]

Files are saved to data/raw/<YYYY_MM>.csv (gzip compressed) and a combined
parquet is written to data/scmd_combined.parquet for fast downstream loading.

The script is resumable: already-downloaded months are skipped unless
--force-refresh is passed.
"""

import argparse
import gzip
import io
import json
import logging
import os
import sys
import time
from pathlib import Path

import pandas as pd
import requests
from tqdm import tqdm

from config import NHSBSA_CKAN_API, SCMD_DATASET_ID, CACHE_DIR, DATA_DIR

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    datefmt="%H:%M:%S",
)
log = logging.getLogger(__name__)

REQUIRED_COLS = {
    "YEAR_MONTH",
    "VMP_PRODUCT_NAME",
    "INDICATIVE_COST",
}

# The actual SCMD column names (note: NHSBSA uses "QUANITY" typo in some releases)
USEFUL_COLS = [
    "YEAR_MONTH",
    "ODS_CODE",
    "VMP_SNOMED_CODE",
    "VMP_PRODUCT_NAME",
    "UNIT_OF_MEASURE_NAME",
    # qty column has a known typo variant — handled in load_csv_file
    "TOTAL_QUANTITY_IN_VMP_UNIT",   # normalised name we write
    "INDICATIVE_COST",
]

# Raw quantity column names seen in the wild
QTY_COL_CANDIDATES = [
    "TOTAL_QUANITY_IN_VMP_UNIT",   # typo present in many releases
    "TOTAL_QUANTITY_IN_VMP_UNIT",  # corrected spelling
    "TOTAL_QUANTITY",              # older format
]


def get_resource_list() -> list[dict]:
    """Return list of all resources for the SCMD dataset via CKAN API."""
    url = f"{NHSBSA_CKAN_API}/package_show"
    resp = requests.get(url, params={"id": SCMD_DATASET_ID}, timeout=30)
    resp.raise_for_status()
    data = resp.json()
    if not data.get("success"):
        raise RuntimeError(f"CKAN API error: {data.get('error')}")
    return data["result"]["resources"]


def download_csv_resource(resource: dict, dest_path: Path, force: bool = False) -> bool:
    """
    Download a single CSV resource, gzip it, and save.
    Returns True if downloaded, False if skipped.
    """
    if dest_path.exists() and not force:
        return False

    url = resource["url"]
    log.info("Downloading %s -> %s", resource.get("name", url), dest_path.name)

    for attempt in range(4):
        try:
            resp = requests.get(url, timeout=120, stream=True)
            resp.raise_for_status()
            break
        except requests.RequestException as e:
            if attempt == 3:
                log.error("Failed after 4 attempts: %s", e)
                return False
            wait = 2 ** (attempt + 1)
            log.warning("Attempt %d failed (%s). Retrying in %ds…", attempt + 1, e, wait)
            time.sleep(wait)

    # Read and write gzipped
    content = resp.content
    dest_path.parent.mkdir(parents=True, exist_ok=True)
    with gzip.open(dest_path, "wb") as f:
        f.write(content)
    log.info("  Saved %d bytes (gzipped) to %s", dest_path.stat().st_size, dest_path)
    return True


def load_csv_file(path: Path) -> pd.DataFrame:
    """Load a gzipped CSV, keeping only useful columns that are present."""
    try:
        if path.suffix == ".gz":
            with gzip.open(path, "rb") as f:
                df = pd.read_csv(f, low_memory=False)
        else:
            df = pd.read_csv(path, low_memory=False)
    except Exception as e:
        log.error("Could not read %s: %s", path, e)
        return pd.DataFrame()

    # Normalise column names
    df.columns = [c.strip().upper().replace(" ", "_") for c in df.columns]

    # Check required columns exist
    missing = REQUIRED_COLS - set(df.columns)
    if missing:
        log.warning("  Skipping %s — missing columns: %s", path.name, missing)
        return pd.DataFrame()

    # Normalise quantity column (deal with NHSBSA typo)
    for raw_qty in QTY_COL_CANDIDATES:
        if raw_qty in df.columns:
            df = df.rename(columns={raw_qty: "TOTAL_QUANTITY_IN_VMP_UNIT"})
            break

    keep = [c for c in USEFUL_COLS if c in df.columns]
    return df[keep].copy()


def build_combined_parquet(
    cache_dir: Path,
    out_path: Path,
    start_ym: str | None,
    end_ym: str | None,
) -> pd.DataFrame:
    """Read all cached gzipped CSV files, concatenate, and write to parquet."""
    files = sorted(cache_dir.glob("*.csv.gz"))
    if not files:
        log.error("No cached CSV files found in %s", cache_dir)
        sys.exit(1)

    frames = []
    for f in tqdm(files, desc="Loading cached CSVs"):
        df = load_csv_file(f)
        if df.empty:
            continue
        # Filter by date range if requested
        if start_ym or end_ym:
            df["YEAR_MONTH"] = df["YEAR_MONTH"].astype(str)
            if start_ym:
                df = df[df["YEAR_MONTH"] >= start_ym.replace("-", "")]
            if end_ym:
                df = df[df["YEAR_MONTH"] <= end_ym.replace("-", "")]
        if not df.empty:
            frames.append(df)

    if not frames:
        log.error("No data after date filtering")
        sys.exit(1)

    combined = pd.concat(frames, ignore_index=True)
    log.info("Combined shape: %s", combined.shape)

    # Parse YEAR_MONTH → proper date
    combined["YEAR_MONTH"] = combined["YEAR_MONTH"].astype(str)
    combined["period"] = pd.to_datetime(
        combined["YEAR_MONTH"].str[:6], format="%Y%m", errors="coerce"
    )

    out_path.parent.mkdir(parents=True, exist_ok=True)
    combined.to_parquet(out_path, index=False, compression="snappy")
    log.info("Written combined parquet: %s (%d rows)", out_path, len(combined))
    return combined


def infer_ym_from_resource_name(name: str) -> str | None:
    """Try to extract YYYY_MM or YYYYMM from a resource name string."""
    import re
    m = re.search(r"(\d{4})[_\-]?(\d{2})", name)
    if m:
        return f"{m.group(1)}_{m.group(2)}"
    return None


def main():
    parser = argparse.ArgumentParser(description="Download NHSBSA SCMD data")
    parser.add_argument("--start", default="2019-01", help="Start YYYY-MM (default 2019-01)")
    parser.add_argument("--end",   default=None,      help="End YYYY-MM (default: latest available)")
    parser.add_argument("--force-refresh", action="store_true", help="Re-download already cached files")
    parser.add_argument("--skip-download", action="store_true", help="Skip download, just rebuild parquet from cache")
    args = parser.parse_args()

    cache_dir = Path(CACHE_DIR)
    cache_dir.mkdir(parents=True, exist_ok=True)
    out_parquet = Path(DATA_DIR) / "scmd_combined.parquet"

    if not args.skip_download:
        log.info("Fetching resource list from NHSBSA CKAN API…")
        try:
            resources = get_resource_list()
        except Exception as e:
            log.error("Could not fetch resource list: %s", e)
            log.error("Check network connectivity and try again, or use --skip-download if you have cached files")
            sys.exit(1)

        log.info("Found %d resources in dataset", len(resources))

        # Filter CSV resources within date range
        downloaded = 0
        skipped = 0
        for res in sorted(resources, key=lambda r: r.get("name", "")):
            name = res.get("name", "") or res.get("description", "")
            fmt  = (res.get("format") or "").upper()
            url  = res.get("url", "")

            if fmt not in ("CSV", "XLSX", "") and "csv" not in url.lower():
                continue

            ym = infer_ym_from_resource_name(name) or infer_ym_from_resource_name(url)
            if ym is None:
                log.debug("Could not parse date from resource name '%s' — skipping", name)
                continue

            # Date range filter
            ym_compact = ym.replace("_", "")
            start_compact = args.start.replace("-", "") if args.start else "000000"
            end_compact   = args.end.replace("-", "")   if args.end   else "999999"
            if not (start_compact <= ym_compact <= end_compact):
                continue

            dest = cache_dir / f"{ym}.csv.gz"
            ok = download_csv_resource(res, dest, force=args.force_refresh)
            if ok:
                downloaded += 1
            else:
                skipped += 1

        log.info("Downloaded: %d, skipped (already cached): %d", downloaded, skipped)

    log.info("Building combined parquet…")
    build_combined_parquet(cache_dir, out_parquet, args.start, args.end)
    log.info("Done. Combined data at: %s", out_parquet)


if __name__ == "__main__":
    main()
