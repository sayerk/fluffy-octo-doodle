"""
Match raw CMS records to the drug reference table using:
1. HCPCS code (exact match — primary for Part B)
2. Generic name (normalised string match — primary for Part D)
3. Brand name (fallback)

Returns enriched DataFrame with disease_area, drug_class, molecule_type,
biosimilar_flag, reference_product added.
"""

import re
import pandas as pd
import numpy as np
from drug_reference import DRUG_REFERENCE, HCPCS_LOOKUP, GENERIC_NAME_LOOKUP, BRAND_NAME_LOOKUP

# Build a deduplicated reference DF (one row per hcpcs_code or generic_name)
def _normalise_name(name: str) -> str:
    """Lowercase, strip spaces/hyphens, remove suffixes like IV/SC/XR."""
    if not isinstance(name, str):
        return ""
    name = name.lower().strip()
    name = re.sub(r"\s+(iv|sc|hcl|injection|infusion|solution|sc\/iv)$", "", name)
    name = name.rstrip(".,;:")
    return name


REF_DF = pd.DataFrame(DRUG_REFERENCE).drop_duplicates(
    subset=["hcpcs_code", "generic_name", "source"], keep="first"
)

# For Part B: HCPCS → metadata mapping
HCPCS_META = (
    REF_DF[REF_DF["hcpcs_code"].notna()]
    .set_index("hcpcs_code")[["generic_name", "brand_name", "disease_area",
                               "drug_class", "molecule_type", "biosimilar_flag",
                               "reference_product", "route", "billing_unit_mg"]]
    .to_dict("index")
)

# For Part D / fallback: generic_name → metadata
GENERIC_META = {}
for row in DRUG_REFERENCE:
    key = _normalise_name(row["generic_name"]) if row["generic_name"] else None
    if key and key not in GENERIC_META:
        GENERIC_META[key] = row

BRAND_META = {}
for row in DRUG_REFERENCE:
    key = _normalise_name(row["brand_name"]) if row["brand_name"] else None
    if key and key not in BRAND_META:
        BRAND_META[key] = row


def _get_meta_hcpcs(hcpcs: str) -> dict:
    """Look up metadata by HCPCS code."""
    if not isinstance(hcpcs, str):
        return {}
    return HCPCS_META.get(hcpcs.upper().strip(), {})


def _get_meta_generic(name: str) -> dict:
    """Look up metadata by normalised generic name. Handles biosimilar suffixes."""
    key = _normalise_name(name)
    if key in GENERIC_META:
        return GENERIC_META[key]
    # Strip biosimilar qualifier (e.g. "rituximab-abbs" → "rituximab")
    base = key.split("-")[0]
    return GENERIC_META.get(base, {})


def _get_meta_brand(name: str) -> dict:
    """Look up metadata by brand name."""
    key = _normalise_name(name)
    if key in BRAND_META:
        return BRAND_META[key]
    # Try first word only (handles "Keytruda 200mg" etc)
    first_word = key.split()[0] if key else ""
    return BRAND_META.get(first_word, {})


META_FIELDS = ["disease_area", "drug_class", "molecule_type",
               "biosimilar_flag", "reference_product", "billing_unit_mg"]


def enrich_dataframe(df: pd.DataFrame) -> pd.DataFrame:
    """
    Add drug metadata columns to a raw CMS dataframe.
    Attempts HCPCS match first, then generic name, then brand name.
    Returns only rows that matched a known mAb/biologic.
    """
    df = df.copy()

    for field in META_FIELDS:
        df[field] = None

    matched_mask = pd.Series(False, index=df.index)

    # ── Pass 1: HCPCS code match (Part B) ──────────────────────────────────────
    if "hcpcs_code" in df.columns:
        for idx, row in df.iterrows():
            meta = _get_meta_hcpcs(str(row.get("hcpcs_code", "")))
            if meta:
                for field in META_FIELDS:
                    df.at[idx, field] = meta.get(field)
                # Override generic/brand name with canonical values if missing
                if pd.isna(df.at[idx, "generic_name"]) or df.at[idx, "generic_name"] == "nan":
                    df.at[idx, "generic_name"] = meta.get("generic_name", "")
                matched_mask.at[idx] = True

    # ── Pass 2: Generic name match (unmatched rows + Part D) ───────────────────
    unmatched = df[~matched_mask].index
    for idx in unmatched:
        meta = _get_meta_generic(str(df.at[idx, "generic_name"] if "generic_name" in df.columns else ""))
        if meta:
            for field in META_FIELDS:
                df.at[idx, field] = meta.get(field)
            matched_mask.at[idx] = True

    # ── Pass 3: Brand name match (still unmatched) ─────────────────────────────
    unmatched2 = df[~matched_mask].index
    for idx in unmatched2:
        meta = _get_meta_brand(str(df.at[idx, "brand_name"] if "brand_name" in df.columns else ""))
        if meta:
            for field in META_FIELDS:
                df.at[idx, field] = meta.get(field)
            matched_mask.at[idx] = True

    matched_df = df[matched_mask].copy()
    print(f"  Matched {matched_mask.sum():,} / {len(df):,} rows to known biologics "
          f"({matched_mask.mean()*100:.1f}%)")
    return matched_df


def filter_biologics_by_name(df: pd.DataFrame) -> pd.DataFrame:
    """
    Broad keyword filter to catch biologics not in the reference table.
    Uses 'mab', known drug name fragments in generic/brand columns.
    """
    MAB_KEYWORDS = [
        "mab", "zumab", "ximab", "mumab", "lumab", "tumab", "numab",
        "imab", "cumab", "dumab", "sumab", "pumab", "fumab",
        # Fusion proteins / other biologics
        "cept", "aflibercept", "etanercept", "abatacept", "alefacept",
        "romiplostim", "eculizumab",
        # Fragment / bispecific patterns
        "bimab", "tanezumab",
    ]
    pattern = "|".join(MAB_KEYWORDS)

    mask = pd.Series(False, index=df.index)
    for col in ["generic_name", "brand_name", "description"]:
        if col in df.columns:
            mask |= df[col].astype(str).str.lower().str.contains(pattern, na=False)

    return df[mask].copy()


if __name__ == "__main__":
    # Quick self-test
    import sys
    sys.path.insert(0, str(__file__).rsplit("/", 1)[0])

    sample = pd.DataFrame({
        "hcpcs_code":  ["J9271", "J9312", "J0178", "J1745", "XXXXX"],
        "generic_name": ["pembrolizumab", "rituximab", "aflibercept", "infliximab", "aspirin"],
        "brand_name":   ["Keytruda", "Rituxan", "Eylea", "Remicade", "Aspirin"],
        "year":         [2022, 2022, 2022, 2022, 2022],
        "total_spending_usd": [1e9, 5e8, 3e8, 2e8, 1e6],
        "source":       ["Part_B"] * 5,
    })

    enriched = enrich_dataframe(sample)
    print(enriched[["hcpcs_code", "generic_name", "disease_area", "drug_class",
                    "biosimilar_flag"]].to_string())
