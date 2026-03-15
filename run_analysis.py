"""
End-to-end runner for the NHS biologic spend analysis pipeline.

Usage:
    # Full pipeline (download + process + analyse)
    python run_analysis.py

    # Skip download if you already have data/raw/*.csv.gz cached
    python run_analysis.py --skip-download

    # Re-download even if cache exists
    python run_analysis.py --force-refresh

    # Only download and process (no charts/tables)
    python run_analysis.py --no-analyse

    # Only re-run analysis (data already processed)
    python run_analysis.py --skip-download --skip-process

    # Limit date range
    python run_analysis.py --start 2021-01 --end 2023-12

Pipeline stages:
    1. download_data.py  — fetch NHSBSA SCMD CSV files, build combined parquet
    2. process_data.py   — filter, aggregate, add metadata
    3. analyse.py        — generate tables and interactive HTML charts
"""

import argparse
import logging
import subprocess
import sys
from pathlib import Path

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    datefmt="%H:%M:%S",
)
log = logging.getLogger(__name__)


def run_stage(name: str, args: list[str]):
    log.info("=" * 60)
    log.info("STAGE: %s", name)
    log.info("=" * 60)
    result = subprocess.run(
        [sys.executable] + args,
        check=False,
    )
    if result.returncode != 0:
        log.error("Stage '%s' exited with code %d", name, result.returncode)
        sys.exit(result.returncode)


def main():
    parser = argparse.ArgumentParser(
        description="NHS biologic spend analysis pipeline",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=__doc__,
    )
    parser.add_argument("--start", default="2019-01",
                        help="Start month YYYY-MM (default: 2019-01)")
    parser.add_argument("--end", default=None,
                        help="End month YYYY-MM (default: latest available)")
    parser.add_argument("--skip-download", action="store_true",
                        help="Skip download stage (use cached data)")
    parser.add_argument("--skip-process", action="store_true",
                        help="Skip processing stage (use existing parquet)")
    parser.add_argument("--no-analyse", action="store_true",
                        help="Skip analysis/visualisation stage")
    parser.add_argument("--force-refresh", action="store_true",
                        help="Re-download even if files are already cached")
    args = parser.parse_args()

    # Stage 1: Download
    if not args.skip_download:
        dl_args = ["download_data.py", "--start", args.start]
        if args.end:
            dl_args += ["--end", args.end]
        if args.force_refresh:
            dl_args.append("--force-refresh")
        run_stage("Download SCMD data", dl_args)
    else:
        log.info("Skipping download stage.")

    # Stage 2: Process
    if not args.skip_process:
        run_stage("Process data", ["process_data.py"])
    else:
        log.info("Skipping processing stage.")

    # Stage 3: Analyse
    if not args.no_analyse:
        run_stage("Analyse and visualise", ["analyse.py"])
    else:
        log.info("Skipping analysis stage.")

    log.info("Pipeline complete.")
    log.info("Tables: outputs/tables/")
    log.info("Charts: outputs/charts/")


if __name__ == "__main__":
    main()
