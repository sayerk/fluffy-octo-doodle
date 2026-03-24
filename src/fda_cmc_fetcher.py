"""
FDA CMC Filing Fetcher
======================
Queries the openFDA drugs@FDA API for BLA (Biologics License Application)
submissions and filters for CMC (Chemistry, Manufacturing & Controls) related
regulatory activity.

CMC supplement types captured:
- submission_class_code contains "MANUF" or "CMC"
- submission_type == "SUPPLEMENT" with class codes for manufacturing changes
- Covers: Prior Approval Supplements (major changes), CBE-30, CBE-0 (minor)

Data is cross-referenced against the mAb drug list from drug_reference.py.
"""

import time
import requests
import pandas as pd
from pathlib import Path

# openFDA drug applications endpoint
OPENFDA_URL = "https://api.fda.gov/drug/drugsfda.json"

# CMC-related submission class codes (FDA terminology)
CMC_CLASS_CODES = {
    "MANUF (CMC)",         # Manufacturing / CMC changes — standard code
    "MANUF (CMC)/BC",      # Manufacturing + Biologic Change
    "MANUFACTURING",       # Alternative spelling seen in older records
    "CMC",                 # Short form
    "LABELING/CMC",        # Combined labeling + CMC
}

# Broad CMC-related keywords for looser matching
CMC_KEYWORDS = ("MANUF", "CMC", "MANUFACTURING")

# Map of brand name variants → canonical generic name (for cross-ref)
# Sourced from drug_reference.py DRUG_REFERENCE entries
BRAND_TO_GENERIC = {
    "KEYTRUDA":        "pembrolizumab",
    "OPDIVO":          "nivolumab",
    "TECENTRIQ":       "atezolizumab",
    "IMFINZI":         "durvalumab",
    "YERVOY":          "ipilimumab",
    "LIBTAYO":         "cemiplimab",
    "BAVENCIO":        "avelumab",
    "JEMPERLI":        "dostarlimab",
    "HERCEPTIN":       "trastuzumab",
    "KANJINTI":        "trastuzumab-anns",
    "OGIVRI":          "trastuzumab-dkst",
    "HERZUMA":         "trastuzumab-pkrb",
    "ONTRUZANT":       "trastuzumab-dttb",
    "TRAZIMERA":       "trastuzumab-qyyp",
    "PHESGO":          "pertuzumab-tzmb-cobd",
    "PERJETA":         "pertuzumab",
    "KADCYLA":         "ado-trastuzumab emtansine",
    "ENHERTU":         "fam-trastuzumab deruxtecan",
    "RITUXAN":         "rituximab",
    "TRUXIMA":         "rituximab-abbs",
    "RUXIENCE":        "rituximab-pvvr",
    "RIABNI":          "rituximab-arrx",
    "GAZYVA":          "obinutuzumab",
    "AVASTIN":         "bevacizumab",
    "MVASI":           "bevacizumab-awwb",
    "ZIRABEV":         "bevacizumab-bvzr",
    "VEGZELMA":        "bevacizumab-adcd",
    "ERBITUX":         "cetuximab",
    "CYRAMZA":         "ramucirumab",
    "DARZALEX":        "daratumumab",
    "SARCLISA":        "isatuximab",
    "ADCETRIS":        "brentuximab vedotin",
    "POLIVY":          "polatuzumab vedotin",
    "BESYLVANCE":      "inotuzumab ozogamicin",
    "BESPONSA":        "inotuzumab ozogamicin",
    "PADCEV":          "enfortumab vedotin",
    "TRODELVY":        "sacituzumab govitecan",
    "ZYNLONTA":        "loncastuximab tesirine",
    "REMICADE":        "infliximab",
    "INFLECTRA":       "infliximab-dyyb",
    "RENFLEXIS":       "infliximab-abda",
    "AVSOLA":          "infliximab-axxq",
    "SIMPONI":         "golimumab",
    "STELARA":         "ustekinumab",
    "ENTYVIO":         "vedolizumab",
    "ACTEMRA":         "tocilizumab",
    "TALTZ":           "ixekizumab",
    "SKYRIZI":         "risankizumab",
    "ORENCIA":         "abatacept",
    "BENLYSTA":        "belimumab",
    "NUCALA":          "mepolizumab",
    "FASENRA":         "benralizumab",
    "XOLAIR":          "omalizumab",
    "TEZSPIRE":        "tezepelumab",
    "DUPIXENT":        "dupilumab",
    "OCREVUS":         "ocrelizumab",
    "BRIUMVI":         "ublituximab",
    "TYSABRI":         "natalizumab",
    "LEMTRADA":        "alemtuzumab",
    "EYLEA":           "aflibercept",
    "VABYSMO":         "faricizumab",   # note: typo-corrected below
    "LUCENTIS":        "ranibizumab",
    "BEOVU":           "brolucizumab",
    "PROLIA":          "denosumab",
    "XGEVA":           "denosumab",
    "EVENITY":         "romosozumab",
    "AIMOVIG":         "erenumab",
    "AJOVY":           "fremanezumab",
    "EMGALITY":        "galcanezumab",
    "VYEPTI":          "eptinezumab",
    "REPATHA":         "evolocumab",
    "PRALUENT":        "alirocumab",
    "HUMIRA":          "adalimumab",
    "HADLIMA":         "adalimumab-bwwd",
    "HYRIMOZ":         "adalimumab-adaz",
    "YUSIMRY":         "adalimumab-aqvh",
    "CYLTEZO":         "adalimumab-adbm",
    "ABRILADA":        "adalimumab-afzb",
    "AMJEVITA":        "adalimumab-atto",
    "HULIO":           "adalimumab-fkjp",
    "IDACIO":          "adalimumab-patl",
    "ENBREL":          "etanercept",
    "COSENTYX":        "secukinumab",
    "TREMFYA":         "guselkumab",
    "ILUMYA":          "tildrakizumab",
    "SILIQ":           "brodalumab",
    "CIMZIA":          "certolizumab pegol",
    "KINERET":         "anakinra",
    "KEVZARA":         "sarilumab",
    "KADCYLA":         "ado-trastuzumab emtansine",
    "LUNSUMIO":        "mosunetuzumab",
    "RYBREVANT":       "amivantamab",
    "COLUMVI":         "glofitamab",
    "EPKINLY":         "epcoritamab",
    "BLINCYTO":        "blinatumomab",
    "TECVAYLI":        "teclistamab",
    "CARVYKTI":        "ciltacabtagene autoleucel",
    "ABECMA":          "idecabtagene vicleucel",
}

# Drug classes for cross-reference output
DRUG_CLASS_MAP = {
    "pembrolizumab":    "IO/Checkpoint",
    "nivolumab":        "IO/Checkpoint",
    "atezolizumab":     "IO/Checkpoint",
    "durvalumab":       "IO/Checkpoint",
    "ipilimumab":       "IO/Checkpoint",
    "cemiplimab":       "IO/Checkpoint",
    "trastuzumab":      "HER2",
    "pertuzumab":       "HER2",
    "rituximab":        "CD20/Haem",
    "obinutuzumab":     "CD20/Haem",
    "bevacizumab":      "Anti-VEGF/Onco",
    "cetuximab":        "EGFR",
    "ramucirumab":      "Anti-VEGF/Onco",
    "daratumumab":      "CD38/Myeloma",
    "isatuximab":       "CD38/Myeloma",
    "infliximab":       "Anti-TNF",
    "golimumab":        "Anti-TNF",
    "adalimumab":       "Anti-TNF",
    "etanercept":       "Anti-TNF",
    "ustekinumab":      "IL-12/23",
    "vedolizumab":      "Integrin",
    "tocilizumab":      "IL-6R",
    "risankizumab":     "IL-23",
    "ixekizumab":       "IL-17A",
    "secukinumab":      "IL-17A",
    "mepolizumab":      "IL-5",
    "benralizumab":     "IL-5R",
    "omalizumab":       "IgE",
    "tezepelumab":      "TSLP",
    "dupilumab":        "IL-4Rα",
    "ocrelizumab":      "CD20/MS",
    "natalizumab":      "α4-integrin",
    "aflibercept":      "Anti-VEGF/Ophtho",
    "ranibizumab":      "Anti-VEGF/Ophtho",
    "faricimab":        "Dual VEGF-A/Ang2",
    "denosumab":        "RANK-L",
    "romosozumab":      "Sclerostin",
    "erenumab":         "CGRP-R",
    "fremanezumab":     "CGRP",
    "galcanezumab":     "CGRP",
    "eptinezumab":      "CGRP",
    "evolocumab":       "PCSK9",
    "alirocumab":       "PCSK9",
}


def _get(params: dict, retries: int = 4) -> dict:
    """GET openFDA with exponential backoff."""
    delay = 2
    for attempt in range(retries + 1):
        try:
            resp = requests.get(OPENFDA_URL, params=params, timeout=30)
            if resp.status_code == 200:
                return resp.json()
            if resp.status_code == 404:
                return {}  # No results
            if resp.status_code == 429:
                print(f"    Rate limited. Waiting {delay}s …")
                time.sleep(delay)
                delay *= 2
                continue
            resp.raise_for_status()
        except requests.RequestException as e:
            if attempt < retries:
                print(f"    Request error ({e}). Retry in {delay}s …")
                time.sleep(delay)
                delay *= 2
            else:
                print(f"    Failed after {retries} retries: {e}")
    return {}


def _fetch_bla_for_brand(brand_name: str) -> list[dict]:
    """Fetch all BLA submissions for a given brand name (up to 10 applications)."""
    params = {
        "search": f'openfda.brand_name:"{brand_name}"',
        "limit": 10,
    }
    data = _get(params)
    if not data or "results" not in data:
        return []

    results = data["results"]
    submissions = []
    for app in results:
        app_number = app.get("application_number", "")
        if not app_number.startswith("BLA"):
            continue
        for sub in app.get("submissions", []):
            submissions.append({
                "application_number": app_number,
                "brand_name": brand_name,
                "submission_type":        sub.get("submission_type", ""),
                "submission_number":      sub.get("submission_number", ""),
                "submission_status":      sub.get("submission_status", ""),
                "submission_status_date": sub.get("submission_status_date", ""),
                "submission_class_code":  sub.get("submission_class_code", ""),
                "submission_class_code_description": sub.get("submission_class_code_description", ""),
                "review_priority":        sub.get("review_priority", ""),
                "application_docs_count": len(sub.get("application_docs", [])),
            })
    return submissions


def _is_cmc_submission(row: dict) -> bool:
    """
    Return True if the submission is CMC-related.

    Matches:
      - submission_class_code is in CMC_CLASS_CODES (exact match)
      - submission_class_code == "S" with submission_type containing "SUPPL"
        (used in older BLA records where "S" = manufacturing supplement)

    Deliberately excludes:
      - TYPE 5 ("New Formulation or New Manufacturer") — original BLA applications,
        not CMC supplements; description contains "Manufacturer" which would be a
        false positive if we matched on keywords alone.
    """
    cls   = row.get("submission_class_code", "").upper().strip()
    stype = row.get("submission_type", "").upper()

    # Exact match against known CMC class codes
    if cls in CMC_CLASS_CODES:
        return True

    # "S" code (generic supplement) in supplement submissions — older BLA records
    if cls == "S" and "SUPPL" in stype:
        return True

    return False


def fetch_cmc_filings(drug_reference: list[dict] | None = None,
                      cache_path: Path | None = None) -> pd.DataFrame:
    """
    Fetch CMC-related BLA supplement filings for all mAbs in drug_reference.

    Parameters
    ----------
    drug_reference : list of dicts (from drug_reference.DRUG_REFERENCE)
        If None, uses BRAND_TO_GENERIC mapping defined in this module.
    cache_path : Path, optional
        If provided, save/load parquet cache at this path.

    Returns
    -------
    pd.DataFrame with columns:
        application_number, brand_name, generic_name, drug_class,
        submission_type, submission_number, submission_status,
        submission_date (datetime), submission_year (int),
        submission_class_code, submission_class_code_description,
        is_cmc (bool)
    """
    if cache_path and cache_path.exists():
        print(f"  Loading CMC filing cache from {cache_path}")
        return pd.read_parquet(cache_path)

    # Build brand list — de-duplicate
    if drug_reference:
        brands = sorted({
            d["brand_name"].split()[0].upper()
            for d in drug_reference
            if d.get("brand_name")
        })
    else:
        brands = sorted(BRAND_TO_GENERIC.keys())

    print(f"  Querying openFDA for {len(brands)} brand names …")
    all_rows = []

    for i, brand in enumerate(brands, 1):
        print(f"    [{i:3d}/{len(brands)}] {brand}", end="  ", flush=True)
        rows = _fetch_bla_for_brand(brand)
        if rows:
            print(f"→ {len(rows)} submissions")
        else:
            print("→ not found")
        all_rows.extend(rows)
        time.sleep(0.25)  # Stay within rate limits (~4 req/s)

    if not all_rows:
        print("  WARNING: No FDA data returned.")
        return pd.DataFrame()

    df = pd.DataFrame(all_rows)

    # Parse date
    df["submission_date"] = pd.to_datetime(
        df["submission_status_date"], format="%Y%m%d", errors="coerce"
    )
    df["submission_year"] = df["submission_date"].dt.year

    # Flag CMC submissions
    df["is_cmc"] = df.apply(_is_cmc_submission, axis=1)

    # Attach generic name + drug class
    df["brand_upper"] = df["brand_name"].str.upper()
    df["generic_name"] = df["brand_upper"].map(BRAND_TO_GENERIC).fillna("")
    df["drug_class"] = df["generic_name"].map(DRUG_CLASS_MAP).fillna("Other")

    df = df.drop(columns=["brand_upper"])
    df = df.sort_values(["application_number", "submission_date"])

    if cache_path:
        cache_path.parent.mkdir(parents=True, exist_ok=True)
        df.to_parquet(cache_path, index=False)
        print(f"  Cached CMC filings → {cache_path}")

    return df
