"""
All analytical outputs for the US Biologic Volume & Spend Analysis.

Outputs:
  1. Top 30 mAbs by Medicare spend (latest year)
  2. Disease area time series
  3. Volume vs price decomposition (top 20)
  4. Biosimilar case studies (rituximab, trastuzumab, bevacizumab, infliximab)
  5. Growth analysis (fastest-growing by volume and spend)
  6. Patient count estimates with Medicare-to-US gross-up
  7. Interactive Plotly time series
"""

import sys
import os
sys.path.insert(0, os.path.dirname(__file__))

import pandas as pd
import numpy as np
import plotly.graph_objects as go
import plotly.express as px
from plotly.subplots import make_subplots
import plotly.io as pio
from pathlib import Path
from drug_reference import DISEASE_AREA_COLORS

OUTPUT_DIR = Path(__file__).parent.parent / "outputs"
CHART_DIR  = OUTPUT_DIR / "charts"
TABLE_DIR  = OUTPUT_DIR / "tables"
CSV_DIR    = OUTPUT_DIR / "csv"
for d in [CHART_DIR, TABLE_DIR, CSV_DIR]:
    d.mkdir(parents=True, exist_ok=True)

pio.templates.default = "plotly_white"

# Medicare disease-specific coverage shares (for gross-up to US total)
MEDICARE_COVERAGE_SHARE = {
    "Oncology":      0.65,   # Medicare covers ~65% of cancer patients
    "Ophthalmology": 0.75,   # AMD predominantly 65+
    "Bone":          0.70,   # Osteoporosis mainly 65+
    "Autoimmune":    0.35,   # RA/IBD skew younger
    "Respiratory":   0.15,   # Severe asthma younger
    "Neurology":     0.50,   # MS mixed age
    "Migraine":      0.20,   # Migraine younger
    "Cardiology":    0.55,   # PCSK9 – cardiovascular risk 55+
    "Other":         0.40,
}


# ─── Helper utilities ──────────────────────────────────────────────────────────

def _fmt_bn(val):
    if pd.isna(val): return "N/A"
    return f"${val/1e9:.2f}B"

def _fmt_m(val):
    if pd.isna(val): return "N/A"
    return f"{val/1e6:.2f}M"

def _cagr(start, end, years):
    if pd.isna(start) or pd.isna(end) or start <= 0 or years <= 0:
        return np.nan
    return (end / start) ** (1 / years) - 1

def _save_fig(fig, name, formats=("html", "png")):
    for fmt in formats:
        path = CHART_DIR / f"{name}.{fmt}"
        if fmt == "html":
            fig.write_html(str(path))
        else:
            try:
                fig.write_image(str(path), width=1400, height=800, scale=2)
            except Exception as e:
                print(f"  WARNING: Could not save {name}.{fmt}: {e}")
    print(f"  Saved chart: {name}")


# ─── Output 1: Top 30 mAbs by Medicare spend ──────────────────────────────────

def output1_top30(master: pd.DataFrame) -> pd.DataFrame:
    """Top 30 mAbs by Medicare Part B spend in latest available year."""
    print("\n=== Output 1: Top 30 mAbs by Medicare spend ===")

    part_b = master[master["source"] == "Part_B"].copy()
    if part_b.empty:
        print("  No Part B data")
        return pd.DataFrame()

    latest_yr = int(part_b["year"].dropna().max())
    prev_yr   = latest_yr - 1
    # Note if 2025 data is present it's Q1-Q2 annualised; flag it
    is_partial = latest_yr == 2025
    print(f"  Latest year: {latest_yr}" + (" (H1 annualised)" if is_partial else ""))

    curr = part_b[part_b["year"] == latest_yr].copy()
    prev = part_b[part_b["year"] == prev_yr].copy()

    # YoY changes — use beneficiaries as volume proxy when dosage units are missing
    merged = curr.merge(
        prev[["generic_name", "hcpcs_code", "total_beneficiaries",
              "total_spending_usd", "total_dosage_units"]].rename(
            columns={"total_beneficiaries": "total_beneficiaries_prev"}),
        on=["generic_name", "hcpcs_code"], suffixes=("", "_prev"), how="left"
    )
    # Prefer dosage-unit growth; fall back to beneficiary growth
    has_units = merged["total_dosage_units"].notna() & merged["total_dosage_units_prev"].notna()
    merged["yoy_vol_growth"] = np.where(
        has_units,
        merged["total_dosage_units"] / merged["total_dosage_units_prev"] - 1,
        merged["total_beneficiaries"] / merged["total_beneficiaries_prev"] - 1
        if "total_beneficiaries_prev" in merged.columns else np.nan,
    )
    merged["yoy_spend_growth"] = (merged["total_spending_usd"] / merged["total_spending_usd_prev"] - 1)

    top30 = (
        merged
        .sort_values("total_spending_usd", ascending=False)
        .head(30)
        .copy()
    )

    # Biosimilar available flag (check if any biosimilar exists for the reference)
    biosim_generics = set(
        master[master["biosimilar_flag"] == True]["reference_product"].dropna().str.lower()
    )
    top30["biosimilar_available"] = top30["generic_name"].str.lower().isin(biosim_generics)

    table = top30[[
        "generic_name", "brand_name", "disease_area", "drug_class",
        "total_beneficiaries", "total_spending_usd", "total_dosage_units",
        "avg_cost_per_beneficiary", "yoy_vol_growth", "yoy_spend_growth",
        "biosimilar_available", "biosimilar_flag",
    ]].copy()

    table.columns = [
        "Drug (INN)", "Brand", "Disease Area", "Drug Class",
        f"Beneficiaries ({latest_yr})", f"Total Spend USD ({latest_yr})",
        f"Dosage Units ({latest_yr})", "Cost/Beneficiary",
        "YoY Vol Growth", "YoY Spend Growth",
        "Biosimilar Available", "Is Biosimilar",
    ]

    # Format for display
    display = table.copy()
    display[f"Total Spend USD ({latest_yr})"] = display[f"Total Spend USD ({latest_yr})"].apply(
        lambda x: f"${x/1e6:,.1f}M" if pd.notna(x) else "N/A"
    )
    display[f"Beneficiaries ({latest_yr})"] = display[f"Beneficiaries ({latest_yr})"].apply(
        lambda x: f"{int(x):,}" if pd.notna(x) else "N/A"
    )
    display["YoY Vol Growth"]   = display["YoY Vol Growth"].apply(
        lambda x: f"{x*100:+.1f}%" if pd.notna(x) else "N/A"
    )
    display["YoY Spend Growth"] = display["YoY Spend Growth"].apply(
        lambda x: f"{x*100:+.1f}%" if pd.notna(x) else "N/A"
    )
    display["Cost/Beneficiary"] = display["Cost/Beneficiary"].apply(
        lambda x: f"${x:,.0f}" if pd.notna(x) else "N/A"
    )

    display.to_csv(TABLE_DIR / "output1_top30_mabs.csv", index=False)
    table.to_csv(CSV_DIR / "top30_mabs_raw.csv", index=False)
    print(f"  Top 30 table saved. Top drug: {table.iloc[0]['Drug (INN)']} "
          f"({_fmt_bn(top30['total_spending_usd'].iloc[0])})")

    # Bar chart
    fig = px.bar(
        top30.head(30),
        x="total_spending_usd",
        y="generic_name",
        color="disease_area",
        color_discrete_map=DISEASE_AREA_COLORS,
        orientation="h",
        title=f"Top 30 mAbs by Medicare Part B Spend ({latest_yr})",
        labels={"total_spending_usd": "Total Medicare Spend (USD)", "generic_name": "Drug (INN)"},
        hover_data=["brand_name", "total_beneficiaries", "yoy_spend_growth"],
    )
    fig.update_layout(
        height=900, yaxis={"categoryorder": "total ascending"},
        xaxis_tickformat="$,.0f",
    )
    _save_fig(fig, "output1_top30_spend")
    return table


# ─── Output 2: Disease area time series ───────────────────────────────────────

def output2_disease_timeseries(master: pd.DataFrame) -> pd.DataFrame:
    """Annual spend and beneficiaries by disease area."""
    print("\n=== Output 2: Disease area time series ===")

    # Include all sources
    agg = (
        master
        .groupby(["year", "disease_area"], dropna=False)
        .agg(
            total_spending_usd=("total_spending_usd", "sum"),
            total_beneficiaries=("total_beneficiaries", "sum"),
            total_dosage_units=("total_dosage_units", "sum"),
            n_drugs=("generic_name", "nunique"),
        )
        .reset_index()
        .sort_values(["year", "total_spending_usd"], ascending=[True, False])
    )

    agg.to_csv(CSV_DIR / "disease_area_timeseries.csv", index=False)
    print(f"  Disease area time series: {len(agg)} rows, "
          f"years {agg['year'].min()}–{agg['year'].max()}")

    # Spend stacked area chart
    fig = make_subplots(
        rows=1, cols=2,
        subplot_titles=("Medicare Biologic Spend by Disease Area ($B)",
                        "Medicare Biologic Beneficiaries by Disease Area (M)"),
        shared_xaxes=False,
    )

    areas = [a for a in DISEASE_AREA_COLORS.keys() if a in agg["disease_area"].unique()]

    for area in areas:
        sub = agg[agg["disease_area"] == area].sort_values("year")
        color = DISEASE_AREA_COLORS.get(area, "#adb5bd")

        fig.add_trace(go.Bar(
            name=area, x=sub["year"], y=sub["total_spending_usd"] / 1e9,
            marker_color=color, legendgroup=area, showlegend=True,
            hovertemplate=f"<b>{area}</b><br>Year: %{{x}}<br>Spend: $%{{y:.2f}}B<extra></extra>",
        ), row=1, col=1)

        fig.add_trace(go.Bar(
            name=area, x=sub["year"], y=sub["total_beneficiaries"] / 1e6,
            marker_color=color, legendgroup=area, showlegend=False,
            hovertemplate=f"<b>{area}</b><br>Year: %{{x}}<br>Beneficiaries: %{{y:.2f}}M<extra></extra>",
        ), row=1, col=2)

    fig.update_layout(
        barmode="stack", height=600,
        title="Medicare Biologic Spend & Beneficiaries by Disease Area",
        legend={"orientation": "v", "x": 1.02},
        yaxis_title="USD Billion", yaxis2_title="Beneficiaries (Millions)",
    )
    _save_fig(fig, "output2_disease_timeseries")
    return agg


# ─── Output 3: Volume vs Price decomposition ──────────────────────────────────

def output3_vol_price_decomp(master: pd.DataFrame) -> pd.DataFrame:
    """Volume vs price decomposition for top 20 Part B drugs."""
    print("\n=== Output 3: Volume vs price decomposition ===")

    part_b = master[master["source"] == "Part_B"].copy()
    if part_b.empty:
        return pd.DataFrame()

    latest_yr = int(part_b["year"].dropna().max())

    top20_names = (
        part_b[part_b["year"] == latest_yr]
        .groupby("generic_name")["total_spending_usd"].sum()
        .nlargest(20).index.tolist()
    )

    rows = []
    fig = make_subplots(
        rows=4, cols=5,
        subplot_titles=top20_names,
        specs=[[{"secondary_y": True}] * 5 for _ in range(4)],
    )

    for i, drug in enumerate(top20_names):
        row_num = i // 5 + 1
        col_num = i % 5 + 1

        sub = part_b[part_b["generic_name"] == drug].sort_values("year")
        sub = sub.groupby("year").agg(
            total_dosage_units=("total_dosage_units", "sum"),
            total_spending_usd=("total_spending_usd", "sum"),
            avg_cost_per_dosage_unit=("avg_cost_per_dosage_unit", "mean"),
            total_beneficiaries=("total_beneficiaries", "sum"),
        ).reset_index()

        # Re-compute indices
        if not sub.empty and sub["total_dosage_units"].dropna().shape[0] > 0:
            base_vol   = sub["total_dosage_units"].dropna().iloc[0]
            base_price = sub["avg_cost_per_dosage_unit"].dropna().iloc[0] if sub["avg_cost_per_dosage_unit"].dropna().shape[0] > 0 else None
            base_spend = sub["total_spending_usd"].dropna().iloc[0]

            sub["vol_idx"]   = sub["total_dosage_units"] / base_vol * 100 if base_vol > 0 else np.nan
            sub["price_idx"] = sub["avg_cost_per_dosage_unit"] / base_price * 100 if base_price and base_price > 0 else np.nan
            sub["spend_idx"] = sub["total_spending_usd"] / base_spend * 100 if base_spend > 0 else np.nan

        rows.append(sub.assign(drug=drug))

        show_legend = (i == 0)

        fig.add_trace(go.Bar(
            x=sub["year"], y=sub["total_dosage_units"] / 1e6,
            name="Dosage Units (M)", marker_color="#457b9d",
            showlegend=show_legend, legendgroup="vol",
        ), row=row_num, col=col_num, secondary_y=False)

        fig.add_trace(go.Scatter(
            x=sub["year"], y=sub["avg_cost_per_dosage_unit"],
            name="Avg Cost/Unit ($)", line={"color": "#e63946", "width": 2},
            showlegend=show_legend, legendgroup="price",
        ), row=row_num, col=col_num, secondary_y=True)

    fig.update_layout(
        height=1200, title="Volume vs Price Decomposition: Top 20 Part B Biologics",
        legend={"orientation": "h", "y": -0.05},
    )
    _save_fig(fig, "output3_vol_price_decomp")

    decomp = pd.concat(rows, ignore_index=True) if rows else pd.DataFrame()
    decomp.to_csv(CSV_DIR / "vol_price_decomp.csv", index=False)
    return decomp


# ─── Output 4: Biosimilar case studies ────────────────────────────────────────

def output4_biosimilar_cases(master: pd.DataFrame) -> dict:
    """Biosimilar entry analysis for rituximab, trastuzumab, bevacizumab, infliximab."""
    print("\n=== Output 4: Biosimilar case studies ===")

    CASES = {
        "rituximab":    {"label": "Rituximab (Rituxan)",    "area": "Oncology"},
        "trastuzumab":  {"label": "Trastuzumab (Herceptin)", "area": "Oncology"},
        "bevacizumab":  {"label": "Bevacizumab (Avastin)",  "area": "Oncology"},
        "infliximab":   {"label": "Infliximab (Remicade)",  "area": "Autoimmune"},
    }

    results = {}

    fig = make_subplots(
        rows=2, cols=2,
        subplot_titles=[c["label"] for c in CASES.values()],
        specs=[[{"secondary_y": True}, {"secondary_y": True}],
               [{"secondary_y": True}, {"secondary_y": True}]],
        vertical_spacing=0.15, horizontal_spacing=0.10,
    )

    part_b = master[master["source"] == "Part_B"].copy()

    for idx, (drug, meta) in enumerate(CASES.items()):
        row_num = idx // 2 + 1
        col_num = idx % 2 + 1

        # Get all molecules in the class (reference + biosimilars)
        class_df = part_b[
            (part_b["generic_name"].str.lower().str.startswith(drug)) |
            (part_b["reference_product"] == drug)
        ].copy()

        if class_df.empty:
            print(f"  No data for {drug}")
            continue

        # Annual class totals — use dosage units where available, beneficiaries otherwise
        annual = class_df.groupby(["year", "biosimilar_flag"]).agg(
            total_dosage_units=("total_dosage_units", "sum"),
            total_spending_usd=("total_spending_usd", "sum"),
            total_beneficiaries=("total_beneficiaries", "sum"),
        ).reset_index()

        # Volume metric: dosage units for 2019-2023; beneficiaries for 2024+
        annual["vol_metric"] = np.where(
            annual["total_dosage_units"].notna() & (annual["total_dosage_units"] > 0),
            annual["total_dosage_units"],
            annual["total_beneficiaries"],
        )
        vol_label = "Beneficiaries" if annual["total_dosage_units"].isna().all() else "Dosage Units (M)"

        ref_ann = annual[~annual["biosimilar_flag"]].sort_values("year")
        bio_ann = annual[annual["biosimilar_flag"]].sort_values("year")

        # Class total volume — restrict to years with dosage unit data for comparability
        class_vol_du = class_df.groupby("year")["total_dosage_units"].sum()
        class_vol_du = class_vol_du[class_vol_du > 0].reset_index()
        class_bene   = class_df.groupby("year")["total_beneficiaries"].sum().reset_index()
        class_spend  = class_df.groupby("year")["total_spending_usd"].sum().reset_index()

        if not class_vol_du.empty:
            spend_for_units = (
                class_df[class_df["year"].isin(class_vol_du["year"])]
                .groupby("year")["total_spending_usd"].sum()
                .reindex(class_vol_du["year"].values)
                .values
            )
            class_vol_du = class_vol_du.copy()
            class_vol_du["blended_price"] = spend_for_units / class_vol_du["total_dosage_units"].values

        # Biosimilar entry year
        bio_first    = int(bio_ann["year"].min()) if not bio_ann.empty else None
        peak_ref_vol = ref_ann[ref_ann["year"].isin(class_vol_du["year"] if not class_vol_du.empty else [])]["vol_metric"].max() if not ref_ann.empty else 0
        if peak_ref_vol == 0:
            peak_ref_vol = ref_ann["vol_metric"].max() if not ref_ann.empty else 0
        latest_class_vol = annual["vol_metric"].groupby(annual["year"]).sum().iloc[-1] if not annual.empty else 0
        latest_bio_vol   = bio_ann[bio_ann["year"] == bio_ann["year"].max()]["vol_metric"].sum() if not bio_ann.empty else 0
        biosim_share_latest = (latest_bio_vol / latest_class_vol * 100) if latest_class_vol > 0 else np.nan

        # Volume "lost" to biosimilar vs incremental
        if not ref_ann.empty and not bio_ann.empty and bio_first:
            ref_latest   = ref_ann[ref_ann["year"] == ref_ann["year"].max()]["vol_metric"].sum()
            vol_lost_pct = (peak_ref_vol - ref_latest) / peak_ref_vol * 100 if peak_ref_vol > 0 else np.nan
            incremental  = (latest_class_vol - peak_ref_vol) / peak_ref_vol * 100 if peak_ref_vol > 0 else np.nan
        else:
            vol_lost_pct = np.nan
            incremental  = np.nan

        results[drug] = {
            "biosim_entry_year": bio_first,
            "peak_ref_vol":      peak_ref_vol,
            "latest_class_vol":  latest_class_vol,
            "biosim_share_latest_pct": biosim_share_latest,
            "ref_vol_loss_pct":  vol_lost_pct,
            "incremental_vol_pct": incremental,
            "class_df": class_df,
        }

        show_l = (idx == 0)

        # Stacked bars: reference + biosimilar volumes (use vol_metric)
        fig.add_trace(go.Bar(
            x=ref_ann["year"], y=ref_ann["vol_metric"] / 1e6,
            name="Reference", marker_color="#457b9d",
            showlegend=show_l, legendgroup="ref",
        ), row=row_num, col=col_num, secondary_y=False)

        if not bio_ann.empty:
            fig.add_trace(go.Bar(
                x=bio_ann["year"], y=bio_ann["vol_metric"] / 1e6,
                name="Biosimilars", marker_color="#2a9d8f",
                showlegend=show_l, legendgroup="bio",
            ), row=row_num, col=col_num, secondary_y=False)

            # Annotate biosimilar entry
            if bio_first:
                fig.add_vline(
                    x=bio_first, line_dash="dash", line_color="orange",
                    row=row_num, col=col_num,
                    annotation_text=f"Biosim entry {bio_first}",
                    annotation_position="top right",
                )

        # Blended price line (only where dosage units exist)
        if not class_vol_du.empty and "blended_price" in class_vol_du.columns:
            fig.add_trace(go.Scatter(
                x=class_vol_du["year"], y=class_vol_du["blended_price"],
                name="Blended price ($/unit)", line={"color": "#e63946", "dash": "dot"},
                showlegend=show_l, legendgroup="price",
            ), row=row_num, col=col_num, secondary_y=True)

        print(f"  {drug}: biosim entry {bio_first}, "
              f"biosim share {biosim_share_latest:.1f}% latest, "
              f"ref vol loss {vol_lost_pct:.1f}%, incremental {incremental:.1f}%")

    fig.update_layout(
        barmode="stack", height=900,
        title="Biosimilar Case Studies: Volume, Biosimilar Share & Blended Price",
        legend={"orientation": "h", "y": -0.08},
    )
    _save_fig(fig, "output4_biosimilar_cases")

    # Summary table
    summary_rows = []
    for drug, r in results.items():
        summary_rows.append({
            "Drug": drug,
            "Biosimilar Entry Year": r["biosim_entry_year"],
            "Peak Reference Volume (M units)": f"{r['peak_ref_vol']/1e6:.2f}" if r['peak_ref_vol'] else "N/A",
            "Latest Class Volume (M units)":   f"{r['latest_class_vol']/1e6:.2f}" if r['latest_class_vol'] else "N/A",
            "Biosimilar Share (Latest %)":     f"{r['biosim_share_latest_pct']:.1f}%" if pd.notna(r['biosim_share_latest_pct']) else "N/A",
            "Reference Vol Loss (%)":          f"{r['ref_vol_loss_pct']:.1f}%" if pd.notna(r['ref_vol_loss_pct']) else "N/A",
            "Incremental Class Vol Growth (%)": f"{r['incremental_vol_pct']:.1f}%" if pd.notna(r['incremental_vol_pct']) else "N/A",
        })
    pd.DataFrame(summary_rows).to_csv(TABLE_DIR / "output4_biosimilar_summary.csv", index=False)
    return results


# ─── Output 5: Growth analysis ────────────────────────────────────────────────

def output5_growth(master: pd.DataFrame) -> pd.DataFrame:
    """10 fastest-growing mAbs by volume and spend over latest 3 years."""
    print("\n=== Output 5: Growth analysis ===")

    part_b = master[master["source"] == "Part_B"].copy()
    if part_b.empty:
        return pd.DataFrame()

    all_years = sorted(part_b["year"].dropna().unique())
    latest_yr = int(all_years[-1])
    # For growth analysis use beneficiaries (available for all years including 2024/2025)
    # Use annual data only: prefer the most recent full-year (2024 Q1-Q4) over partial 2025
    # Compare latest complete-year vs 3 years prior
    annual_b = part_b[part_b["quarter_label"].isin(["annual", "Q1-Q4"])
                      if "quarter_label" in part_b.columns
                      else pd.Series(True, index=part_b.index)].copy()
    compare_yr = int(annual_b["year"].dropna().max())
    start_yr   = compare_yr - 3
    n_years    = 3

    latest_df = annual_b[annual_b["year"] == compare_yr].groupby("generic_name").agg(
        spend_latest=("total_spending_usd", "sum"),
        vol_latest=("total_dosage_units", "sum"),
        benes_latest=("total_beneficiaries", "sum"),
        disease_area=("disease_area", "first"),
    ).reset_index()

    start_df = annual_b[annual_b["year"] == start_yr].groupby("generic_name").agg(
        spend_start=("total_spending_usd", "sum"),
        vol_start=("total_dosage_units", "sum"),
        benes_start=("total_beneficiaries", "sum"),
    ).reset_index()

    merged = latest_df.merge(start_df, on="generic_name", how="inner")
    # Use beneficiaries CAGR as primary volume metric (works for 2024 too)
    merged["vol_cagr"]   = merged.apply(
        lambda r: _cagr(r["benes_start"], r["benes_latest"], n_years), axis=1)
    merged["spend_cagr"] = merged.apply(
        lambda r: _cagr(r["spend_start"], r["spend_latest"], n_years), axis=1)
    merged["benes_cagr"] = merged["vol_cagr"]

    # Minimum threshold to filter out tiny drugs
    merged = merged[merged["spend_latest"] > 1e7]  # >$10M spend in latest year

    top_vol   = merged.nlargest(10, "vol_cagr")
    top_spend = merged.nlargest(10, "spend_cagr")
    divergent = merged.copy()
    divergent["vol_spend_gap"] = divergent["vol_cagr"] - divergent["spend_cagr"]

    print(f"  Fastest vol growers: {top_vol['generic_name'].tolist()}")
    print(f"  Fastest spend growers: {top_spend['generic_name'].tolist()}")

    # Combined chart
    fig = make_subplots(rows=1, cols=2, subplot_titles=(
        f"Top 10: Beneficiary CAGR ({start_yr}–{compare_yr})",
        f"Top 10: Spend CAGR ({start_yr}–{compare_yr})",
    ))

    fig.add_trace(go.Bar(
        y=top_vol["generic_name"], x=top_vol["vol_cagr"] * 100,
        orientation="h", marker_color="#457b9d",
        text=[f"{x:.0f}%" for x in top_vol["vol_cagr"] * 100],
        textposition="outside", name="Volume CAGR",
    ), row=1, col=1)

    fig.add_trace(go.Bar(
        y=top_spend["generic_name"], x=top_spend["spend_cagr"] * 100,
        orientation="h", marker_color="#e63946",
        text=[f"{x:.0f}%" for x in top_spend["spend_cagr"] * 100],
        textposition="outside", name="Spend CAGR",
    ), row=1, col=2)

    fig.update_layout(
        height=600, showlegend=False,
        title=f"Fastest-Growing Biologics: {start_yr}–{compare_yr} (Medicare Part B)",
        xaxis_title="CAGR (%)", xaxis2_title="CAGR (%)",
    )
    fig.update_xaxes(ticksuffix="%")
    _save_fig(fig, "output5_growth")

    merged.to_csv(CSV_DIR / "growth_analysis.csv", index=False)

    # Scatter: vol CAGR vs spend CAGR (divergence chart)
    fig2 = px.scatter(
        merged, x="vol_cagr", y="spend_cagr",
        text="generic_name", color="disease_area",
        color_discrete_map=DISEASE_AREA_COLORS,
        title=f"Volume (Beneficiary) vs Spend CAGR ({start_yr}–{compare_yr}): Biosimilar Effect",
        labels={"vol_cagr": "Volume CAGR", "spend_cagr": "Spend CAGR"},
        size="spend_latest", size_max=50,
    )
    fig2.update_traces(textposition="top center")
    # Diagonal reference line
    rng = [merged[["vol_cagr", "spend_cagr"]].min().min() - 0.05,
           merged[["vol_cagr", "spend_cagr"]].max().max() + 0.05]
    fig2.add_shape(type="line", x0=rng[0], y0=rng[0], x1=rng[1], y1=rng[1],
                   line={"dash": "dash", "color": "gray"})
    fig2.update_layout(height=700)
    fig2.update_xaxes(tickformat=".0%")
    fig2.update_yaxes(tickformat=".0%")
    _save_fig(fig2, "output5_growth_scatter")

    return merged


# ─── Output 6: Patient count estimates ────────────────────────────────────────

def output6_patient_estimates(master: pd.DataFrame) -> pd.DataFrame:
    """
    Medicare beneficiary time series and gross-up to US total.
    """
    print("\n=== Output 6: Patient count estimates ===")

    # Use all sources but sum beneficiaries carefully (avoid double-counting)
    # Part B and Part D can overlap for some drugs – use one source per drug
    bene = master.copy()

    # For drugs available in both Part B and Part D, prefer Part B (IV) counts
    # Use max beneficiaries per (year, generic_name) across sources
    bene_agg = (
        bene
        .groupby(["year", "generic_name", "disease_area"])
        .agg(total_beneficiaries=("total_beneficiaries", "max"))
        .reset_index()
    )

    # Disease-area annual total
    da_bene = (
        bene_agg
        .groupby(["year", "disease_area"])
        .agg(
            medicare_beneficiaries=("total_beneficiaries", "sum"),
            n_drugs=("generic_name", "nunique"),
        )
        .reset_index()
    )

    # US gross-up
    da_bene["medicare_coverage_share"] = da_bene["disease_area"].map(MEDICARE_COVERAGE_SHARE).fillna(0.40)
    da_bene["us_patient_estimate"] = (
        da_bene["medicare_beneficiaries"] / da_bene["medicare_coverage_share"]
    )

    # Total across all disease areas
    total_bene = (
        da_bene.groupby("year")
        .agg(
            total_medicare=("medicare_beneficiaries", "sum"),
            total_us_estimate=("us_patient_estimate", "sum"),
        )
        .reset_index()
    )

    da_bene.to_csv(CSV_DIR / "patient_estimates_by_disease.csv", index=False)
    total_bene.to_csv(CSV_DIR / "patient_estimates_total.csv", index=False)

    # Plot
    fig = make_subplots(rows=1, cols=2,
        subplot_titles=("Medicare Beneficiaries on Biologics (M)",
                        "Estimated US Patients on Biologics (M)"))

    for area in [a for a in DISEASE_AREA_COLORS if a in da_bene["disease_area"].unique()]:
        sub = da_bene[da_bene["disease_area"] == area].sort_values("year")
        color = DISEASE_AREA_COLORS.get(area, "#adb5bd")

        fig.add_trace(go.Bar(
            x=sub["year"], y=sub["medicare_beneficiaries"] / 1e6,
            name=area, marker_color=color, legendgroup=area, showlegend=True,
        ), row=1, col=1)

        fig.add_trace(go.Bar(
            x=sub["year"], y=sub["us_patient_estimate"] / 1e6,
            name=area, marker_color=color, legendgroup=area, showlegend=False,
        ), row=1, col=2)

    fig.update_layout(
        barmode="stack", height=600,
        title="Biologic Patient Counts: Medicare vs Estimated US Total",
        legend={"orientation": "v", "x": 1.02},
        yaxis_title="Patients (Millions)", yaxis2_title="Patients (Millions)",
    )
    _save_fig(fig, "output6_patient_estimates")

    # CAGR summary
    if len(total_bene) >= 2:
        ymin = int(total_bene["year"].min())
        ymax = int(total_bene["year"].max())
        nyrs = ymax - ymin
        bene_start = total_bene[total_bene["year"] == ymin]["total_medicare"].values[0]
        bene_end   = total_bene[total_bene["year"] == ymax]["total_medicare"].values[0]
        cagr = _cagr(bene_start, bene_end, nyrs)
        print(f"  Medicare biologic beneficiaries CAGR {ymin}–{ymax}: {cagr*100:.1f}%")
        print(f"  Latest year: {_fmt_m(bene_end)} Medicare, "
              f"~{_fmt_m(total_bene[total_bene['year']==ymax]['total_us_estimate'].values[0])} US")

    return da_bene


# ─── Output 7: Interactive master time series ──────────────────────────────────

def output7_interactive_timeseries(master: pd.DataFrame, class_agg: pd.DataFrame) -> go.Figure:
    """
    Interactive Plotly chart: stacked spend by disease area + beneficiaries line.
    """
    print("\n=== Output 7: Interactive time series ===")

    total_by_year = (
        master.groupby("year")
        .agg(
            total_spending_usd=("total_spending_usd", "sum"),
            total_beneficiaries=("total_beneficiaries", "sum"),
        )
        .reset_index()
        .sort_values("year")
    )

    da_year = (
        master.groupby(["year", "disease_area"])
        .agg(
            total_spending_usd=("total_spending_usd", "sum"),
            total_beneficiaries=("total_beneficiaries", "sum"),
        )
        .reset_index()
        .sort_values("year")
    )

    fig = make_subplots(specs=[[{"secondary_y": True}]])

    areas = [a for a in DISEASE_AREA_COLORS.keys() if a in da_year["disease_area"].unique()]
    for area in areas:
        sub = da_year[da_year["disease_area"] == area].sort_values("year")
        fig.add_trace(go.Bar(
            x=sub["year"], y=sub["total_spending_usd"] / 1e9,
            name=area, marker_color=DISEASE_AREA_COLORS.get(area, "#adb5bd"),
            hovertemplate=f"<b>{area}</b><br>Year: %{{x}}<br>Spend: $%{{y:.2f}}B<extra></extra>",
        ), secondary_y=False)

    fig.add_trace(go.Scatter(
        x=total_by_year["year"],
        y=total_by_year["total_beneficiaries"] / 1e6,
        name="Beneficiaries (M)", line={"color": "black", "width": 3, "dash": "dot"},
        marker={"size": 8}, mode="lines+markers",
        hovertemplate="<b>Total Beneficiaries</b><br>Year: %{x}<br>%{y:.2f}M<extra></extra>",
    ), secondary_y=True)

    # YoY growth annotations on beneficiaries
    for i in range(1, len(total_by_year)):
        yr   = total_by_year.iloc[i]["year"]
        prev = total_by_year.iloc[i - 1]["total_beneficiaries"]
        curr = total_by_year.iloc[i]["total_beneficiaries"]
        if prev > 0:
            pct = (curr / prev - 1) * 100
            fig.add_annotation(
                x=yr, y=curr / 1e6,
                text=f"+{pct:.0f}%" if pct >= 0 else f"{pct:.0f}%",
                showarrow=False, yanchor="bottom",
                font={"size": 9, "color": "black"},
                yref="y2",
            )

    fig.update_layout(
        barmode="stack",
        title={
            "text": "US Medicare Biologic Spend & Patient Volume (2017–2024)<br>"
                    "<sup>Source: CMS Medicare Part B + Part D Spending by Drug</sup>",
            "x": 0.5, "xanchor": "center",
        },
        xaxis_title="Year",
        yaxis_title="Total Medicare Spend (USD Billion)",
        yaxis2_title="Total Beneficiaries (Millions)",
        height=700,
        legend={"orientation": "v", "x": 1.05},
        hovermode="x unified",
        annotations=[
            {
                "text": "Note: Covers Medicare Part B (IV biologics) and Part D (SC biologics). "
                        "Medicare represents ~35-40% of total US drug spend.",
                "xref": "paper", "yref": "paper",
                "x": 0, "y": -0.12, "showarrow": False,
                "font": {"size": 10, "color": "gray"},
            }
        ],
    )
    fig.update_yaxes(tickprefix="$", ticksuffix="B", secondary_y=False)
    fig.update_yaxes(ticksuffix="M", secondary_y=True)

    _save_fig(fig, "output7_master_timeseries")
    return fig


# ─── Concentration analysis ───────────────────────────────────────────────────

def concentration_analysis(master: pd.DataFrame) -> pd.DataFrame:
    """Calculate share of total biologic spend by top N drugs."""
    print("\n=== Concentration Analysis ===")

    part_b = master[master["source"] == "Part_B"].copy()
    if part_b.empty:
        return pd.DataFrame()

    latest_yr = int(part_b["year"].dropna().max())
    curr = part_b[part_b["year"] == latest_yr].groupby("generic_name")["total_spending_usd"].sum()
    curr = curr.sort_values(ascending=False)
    total = curr.sum()

    rows = []
    cum = 0
    for n, (drug, spend) in enumerate(curr.items(), 1):
        cum += spend
        if n in [1, 5, 10, 20, 30] or n == len(curr):
            rows.append({
                "Top N": n,
                "Cumulative Spend ($B)": cum / 1e9,
                "Share of Total (%)": cum / total * 100,
            })

    print(f"  Top 5 = {rows[1]['Share of Total (%)']:.1f}% of total Part B biologic spend")
    print(f"  Top 10 = {rows[2]['Share of Total (%)']:.1f}%")

    conc_df = pd.DataFrame(rows)
    conc_df.to_csv(TABLE_DIR / "concentration_analysis.csv", index=False)

    # Lorenz / pareto chart
    cumshare = (curr.cumsum() / total * 100).reset_index()
    cumshare.columns = ["drug", "cum_share"]
    cumshare["rank"] = range(1, len(cumshare) + 1)

    fig = go.Figure()
    fig.add_trace(go.Scatter(
        x=cumshare["rank"], y=cumshare["cum_share"],
        mode="lines+markers", name="Cumulative spend share",
        line={"color": "#e63946"},
    ))
    fig.add_hline(y=80, line_dash="dash", line_color="gray",
                  annotation_text="80% of spend")
    fig.update_layout(
        title=f"Concentration of Medicare Part B Biologic Spend ({latest_yr})",
        xaxis_title="Number of drugs (ranked by spend)",
        yaxis_title="Cumulative share of total spend (%)",
        height=500,
    )
    _save_fig(fig, "concentration_pareto")
    return conc_df


# ─── Manufacturing volume estimation ──────────────────────────────────────────

def manufacturing_volume(master: pd.DataFrame) -> pd.DataFrame:
    """
    Estimate aggregate kg of mAb API consumed via Medicare Part B
    using beneficiaries × standard dosing × mg per dose.
    """
    print("\n=== Manufacturing Volume Estimation ===")
    from drug_reference import STANDARD_DOSING_MG_PER_PATIENT_YEAR

    part_b = master[master["source"] == "Part_B"].copy()
    if part_b.empty:
        return pd.DataFrame()

    part_b["mg_per_patient_year"] = part_b["generic_name"].map(STANDARD_DOSING_MG_PER_PATIENT_YEAR)

    mask = part_b["mg_per_patient_year"].notna() & part_b["total_beneficiaries"].notna()
    part_b.loc[mask, "estimated_kg_api"] = (
        part_b.loc[mask, "total_beneficiaries"] *
        part_b.loc[mask, "mg_per_patient_year"] / 1e6  # mg → kg
    )

    annual_kg = (
        part_b[mask]
        .groupby(["year", "disease_area"])
        .agg(
            estimated_kg_api=("estimated_kg_api", "sum"),
            n_patients=("total_beneficiaries", "sum"),
        )
        .reset_index()
    )

    total_kg = annual_kg.groupby("year")["estimated_kg_api"].sum().reset_index()
    total_kg.columns = ["year", "total_kg_api"]

    if len(total_kg) >= 2:
        ymin  = int(total_kg["year"].min())
        ymax  = int(total_kg["year"].max())
        nyrs  = ymax - ymin
        kg_s  = total_kg[total_kg["year"] == ymin]["total_kg_api"].values[0]
        kg_e  = total_kg[total_kg["year"] == ymax]["total_kg_api"].values[0]
        cagr  = _cagr(kg_s, kg_e, nyrs)
        print(f"  mAb API kg CAGR {ymin}–{ymax}: {cagr*100:.1f}%")
        print(f"  Latest year estimated API (Medicare Part B): {kg_e:,.0f} kg")

    annual_kg.to_csv(CSV_DIR / "manufacturing_volume.csv", index=False)

    fig = go.Figure()
    for area in [a for a in DISEASE_AREA_COLORS if a in annual_kg["disease_area"].unique()]:
        sub = annual_kg[annual_kg["disease_area"] == area].sort_values("year")
        fig.add_trace(go.Bar(
            x=sub["year"], y=sub["estimated_kg_api"],
            name=area, marker_color=DISEASE_AREA_COLORS.get(area, "#adb5bd"),
        ))

    fig.update_layout(
        barmode="stack",
        title="Estimated mAb API Volume (kg): Medicare Part B — Proxy for Manufacturing Demand",
        xaxis_title="Year", yaxis_title="Estimated API (kg)",
        height=600,
        annotations=[{
            "text": "Note: Estimated using beneficiaries × standard dosing per patient-year. "
                    "Medicare covers ~35-40% of US mAb consumption.",
            "xref": "paper", "yref": "paper",
            "x": 0, "y": -0.12, "showarrow": False,
            "font": {"size": 10, "color": "gray"},
        }],
    )
    _save_fig(fig, "manufacturing_volume")
    return annual_kg


# ─── Vol vs Spend decomposition summary ───────────────────────────────────────

def spend_decomposition(master: pd.DataFrame) -> pd.DataFrame:
    """
    Aggregate Part B spend decomposition: what % of year-on-year spend growth
    is driven by volume vs price?
    """
    print("\n=== Spend vs Volume Decomposition (Aggregate) ===")

    part_b = master[master["source"] == "Part_B"].copy()
    if part_b.empty:
        return pd.DataFrame()

    # Restrict to rows with dosage unit data (2019-2023 annual) for price decomposition
    part_b_units = part_b[part_b["total_dosage_units"].notna() & (part_b["total_dosage_units"] > 0)]

    annual = part_b_units.groupby("year").agg(
        total_spending=("total_spending_usd", "sum"),
        total_units=("total_dosage_units", "sum"),
        total_benes=("total_beneficiaries", "sum"),
    ).reset_index().sort_values("year")

    annual["implied_avg_price"] = annual["total_spending"] / annual["total_units"]

    rows = []
    for i in range(1, len(annual)):
        curr = annual.iloc[i]
        prev = annual.iloc[i - 1]

        # Laspeyres decomposition
        delta_spend = curr["total_spending"] - prev["total_spending"]
        if (delta_spend == 0 or prev["total_spending"] == 0 or
                np.isnan(curr["implied_avg_price"]) or np.isnan(prev["implied_avg_price"]) or
                prev["total_units"] == 0):
            continue

        price_effect = (curr["implied_avg_price"] - prev["implied_avg_price"]) * prev["total_units"]
        vol_effect   = (curr["total_units"] - prev["total_units"]) * prev["implied_avg_price"]
        mix_effect   = delta_spend - price_effect - vol_effect

        rows.append({
            "year": int(curr["year"]),
            "spend_growth_pct":     delta_spend / prev["total_spending"] * 100,
            "vol_growth_pct":       (curr["total_units"] - prev["total_units"]) / prev["total_units"] * 100,
            "price_growth_pct":     (curr["implied_avg_price"] - prev["implied_avg_price"]) / prev["implied_avg_price"] * 100,
            "vol_effect_share":     vol_effect / delta_spend * 100,
            "price_effect_share":   price_effect / delta_spend * 100,
            "mix_effect_share":     mix_effect / delta_spend * 100,
        })

    decomp = pd.DataFrame(rows)
    if not decomp.empty:
        avg_vol   = decomp["vol_effect_share"].mean()
        avg_price = decomp["price_effect_share"].mean()
        print(f"  Average volume-driven share of spend growth: {avg_vol:.1f}%")
        print(f"  Average price-driven share: {avg_price:.1f}%")

        decomp.to_csv(CSV_DIR / "spend_decomposition.csv", index=False)

        # Waterfall-style stacked bar
        fig = go.Figure()
        fig.add_trace(go.Bar(name="Volume Effect",
            x=decomp["year"], y=decomp["vol_effect_share"], marker_color="#457b9d"))
        fig.add_trace(go.Bar(name="Price Effect",
            x=decomp["year"], y=decomp["price_effect_share"], marker_color="#e63946"))
        fig.add_trace(go.Bar(name="Mix Effect",
            x=decomp["year"], y=decomp["mix_effect_share"], marker_color="#f4a261"))
        fig.add_trace(go.Scatter(
            x=decomp["year"], y=decomp["spend_growth_pct"],
            mode="lines+markers", name="Total Spend Growth (%)",
            line={"color": "black", "width": 2},
        ))
        fig.update_layout(
            barmode="relative",
            title="Medicare Part B Biologic Spend Growth Decomposition (Volume vs Price)",
            xaxis_title="Year", yaxis_title="% Contribution to Spend Growth",
            height=550,
        )
        _save_fig(fig, "spend_decomposition")

    return decomp


if __name__ == "__main__":
    from build_master_dataset import build_master, compute_indices
    from cms_fetcher import fetch_all_sources

    raw = fetch_all_sources()
    master = build_master(raw)
    master = compute_indices(master)
    class_agg = master.groupby(["year", "disease_area"]).agg(
        total_spending_usd=("total_spending_usd", "sum"),
        total_beneficiaries=("total_beneficiaries", "sum"),
    ).reset_index()

    output1_top30(master)
    output2_disease_timeseries(master)
    output3_vol_price_decomp(master)
    output4_biosimilar_cases(master)
    output5_growth(master)
    output6_patient_estimates(master)
    output7_interactive_timeseries(master, class_agg)
    concentration_analysis(master)
    manufacturing_volume(master)
    spend_decomposition(master)
    print("\nAll outputs complete.")
