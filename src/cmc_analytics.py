"""
CMC Filing Analytics
====================
Analyses FDA BLA CMC (Chemistry, Manufacturing & Controls) supplement
submissions for mAb biologics.

Outputs:
  1. cmc_annual_trend.csv / chart  — Total CMC filings per year (all mAbs)
  2. cmc_by_drug.csv / chart       — Top 25 drugs by cumulative CMC filings
  3. cmc_by_class.csv / chart      — CMC filings by drug class over time
  4. cmc_submission_types.csv      — Breakdown by submission type (PA, CBE, etc.)
  5. cmc_vs_volume.csv / chart     — CMC activity vs Medicare beneficiary volume
  6. cmc_key_findings.md           — Narrative summary
"""

import warnings
warnings.filterwarnings("ignore")

import pandas as pd
import numpy as np
from pathlib import Path

try:
    import plotly.graph_objects as go
    import plotly.express as px
    from plotly.subplots import make_subplots
    PLOTLY = True
except ImportError:
    PLOTLY = False
    print("  plotly not available — skipping HTML charts")

try:
    import kaleido  # noqa: F401
    KALEIDO = True
except ImportError:
    KALEIDO = False

OUTPUT_DIR = Path(__file__).parent.parent / "outputs"
CSV_DIR    = OUTPUT_DIR / "csv"
CHART_DIR  = OUTPUT_DIR / "charts"

CHART_BG   = "#0d1117"
CHART_TEXT = "#e6edf3"
CHART_GRID = "#21262d"
PALETTE    = px.colors.qualitative.Plotly if PLOTLY else []

# Submission type classification
SUBMISSION_TYPE_LABELS = {
    "ORIG":       "Original BLA",
    "SUPPL":      "Supplement",
    "SUPPLEMENT": "Supplement",
    "EFFICACY":   "Efficacy Supplement",
    "LABELING":   "Labeling Supplement",
}


# ─────────────────────────────────────────────────────────────────────────────
# Helpers
# ─────────────────────────────────────────────────────────────────────────────

def _save_chart(fig, name: str):
    """Save plotly figure as HTML and (if kaleido + Chrome) PNG."""
    html_path = CHART_DIR / f"{name}.html"
    fig.write_html(str(html_path))
    print(f"    Saved: {html_path.name}")
    if KALEIDO:
        try:
            png_path = CHART_DIR / f"{name}.png"
            fig.write_image(str(png_path), width=1400, height=700, scale=2)
            print(f"    Saved: {png_path.name}")
        except Exception:
            pass  # Chrome not available in this environment


def _dark_layout(fig, title: str, height: int = 600) -> go.Figure:
    fig.update_layout(
        title=dict(text=title, font=dict(size=16, color=CHART_TEXT)),
        paper_bgcolor=CHART_BG,
        plot_bgcolor=CHART_BG,
        font=dict(color=CHART_TEXT, size=12),
        height=height,
        legend=dict(bgcolor=CHART_BG, bordercolor=CHART_GRID),
        xaxis=dict(gridcolor=CHART_GRID, linecolor=CHART_GRID),
        yaxis=dict(gridcolor=CHART_GRID, linecolor=CHART_GRID),
        margin=dict(t=80, b=60, l=80, r=40),
    )
    return fig


# ─────────────────────────────────────────────────────────────────────────────
# Output 1: Annual CMC filing trend
# ─────────────────────────────────────────────────────────────────────────────

def cmc_annual_trend(df: pd.DataFrame) -> pd.DataFrame:
    """Annual count of CMC supplement filings (approved + pending)."""
    cmc = df[df["is_cmc"]].copy()

    # Focus on 2010–2024 (exclude partial earliest years and future)
    cmc = cmc[cmc["submission_year"].between(2010, 2024)]

    trend = (
        cmc.groupby("submission_year")
           .size()
           .reset_index(name="cmc_filings")
    )
    trend["cmc_filings_3yr_avg"] = (
        trend["cmc_filings"].rolling(3, center=True, min_periods=1).mean()
    )

    # Also count unique drugs with at least one CMC filing per year
    drug_counts = (
        cmc[cmc["generic_name"] != ""]
           .groupby("submission_year")["generic_name"]
           .nunique()
           .reset_index(name="drugs_with_cmc")
    )
    trend = trend.merge(drug_counts, on="submission_year", how="left")
    trend["drugs_with_cmc"] = trend["drugs_with_cmc"].fillna(0).astype(int)

    CSV_DIR.mkdir(parents=True, exist_ok=True)
    trend.to_csv(CSV_DIR / "cmc_annual_trend.csv", index=False)

    if PLOTLY:
        fig = make_subplots(specs=[[{"secondary_y": True}]])

        fig.add_trace(
            go.Bar(
                x=trend["submission_year"],
                y=trend["cmc_filings"],
                name="CMC Filings",
                marker_color="#2ea043",
                opacity=0.8,
            ),
            secondary_y=False,
        )
        fig.add_trace(
            go.Scatter(
                x=trend["submission_year"],
                y=trend["cmc_filings_3yr_avg"],
                name="3-Year Rolling Avg",
                mode="lines",
                line=dict(color="#f0883e", width=2.5, dash="dot"),
            ),
            secondary_y=False,
        )
        fig.add_trace(
            go.Scatter(
                x=trend["submission_year"],
                y=trend["drugs_with_cmc"],
                name="Unique Drugs (RHS)",
                mode="lines+markers",
                line=dict(color="#79c0ff", width=2),
                marker=dict(size=6),
            ),
            secondary_y=True,
        )

        fig.update_yaxes(
            title_text="CMC Supplement Filings", secondary_y=False,
            gridcolor=CHART_GRID
        )
        fig.update_yaxes(
            title_text="Unique Drugs with CMC Activity", secondary_y=True,
            gridcolor=CHART_GRID
        )

        _dark_layout(fig, "Annual mAb CMC Supplement Filings (FDA BLA, 2010–2024)")
        CHART_DIR.mkdir(parents=True, exist_ok=True)
        _save_chart(fig, "cmc_annual_trend")

    print(f"  [CMC-1] Annual trend: {len(trend)} years, "
          f"peak={trend.set_index('submission_year')['cmc_filings'].idxmax()} "
          f"({trend['cmc_filings'].max()} filings)")
    return trend


# ─────────────────────────────────────────────────────────────────────────────
# Output 2: Top drugs by CMC filing volume
# ─────────────────────────────────────────────────────────────────────────────

def cmc_by_drug(df: pd.DataFrame) -> pd.DataFrame:
    """Top 25 drugs ranked by cumulative CMC filings."""
    cmc = df[df["is_cmc"] & (df["generic_name"] != "")].copy()
    cmc = cmc[cmc["submission_year"].between(2010, 2024)]

    # Normalise generic_name: strip suffixes for biosimilar grouping (optional)
    by_drug = (
        cmc.groupby(["generic_name", "drug_class"])
           .agg(
               total_cmc_filings=("submission_date", "count"),
               first_filing_year=("submission_year", "min"),
               last_filing_year=("submission_year", "max"),
               approved_count=("submission_status", lambda x: (x.str.upper() == "AP").sum()),
           )
           .reset_index()
           .sort_values("total_cmc_filings", ascending=False)
    )
    by_drug["approval_rate"] = (
        by_drug["approved_count"] / by_drug["total_cmc_filings"] * 100
    ).round(1)

    top25 = by_drug.head(25)
    top25.to_csv(CSV_DIR / "cmc_by_drug.csv", index=False)

    if PLOTLY:
        fig = go.Figure()
        fig.add_trace(go.Bar(
            y=top25["generic_name"],
            x=top25["total_cmc_filings"],
            orientation="h",
            marker=dict(
                color=top25["total_cmc_filings"],
                colorscale="Viridis",
                showscale=True,
                colorbar=dict(title="Filings", tickfont=dict(color=CHART_TEXT)),
            ),
            text=top25["total_cmc_filings"],
            textposition="outside",
            textfont=dict(color=CHART_TEXT, size=11),
            hovertemplate=(
                "<b>%{y}</b><br>"
                "CMC Filings: %{x}<br>"
                "<extra></extra>"
            ),
        ))

        _dark_layout(
            fig,
            "Top 25 mAbs by Cumulative CMC Supplement Filings (2010–2024)",
            height=700,
        )
        fig.update_layout(
            yaxis=dict(autorange="reversed"),
            xaxis_title="Total CMC Filings",
        )
        _save_chart(fig, "cmc_by_drug")

    print(f"  [CMC-2] Top drug: {by_drug.iloc[0]['generic_name']} "
          f"({by_drug.iloc[0]['total_cmc_filings']} CMC filings)")
    return by_drug


# ─────────────────────────────────────────────────────────────────────────────
# Output 3: CMC filings by drug class over time
# ─────────────────────────────────────────────────────────────────────────────

def cmc_by_class(df: pd.DataFrame) -> pd.DataFrame:
    """Stacked area chart: CMC filings by therapeutic class per year."""
    cmc = df[df["is_cmc"] & (df["generic_name"] != "")].copy()
    cmc = cmc[cmc["submission_year"].between(2010, 2024)]

    # Simplify drug classes to broader groups
    CLASS_ROLLUP = {
        "IO/Checkpoint": "Oncology – Immunotherapy",
        "HER2":          "Oncology – HER2",
        "CD20/Haem":     "Oncology – CD20/Haem",
        "Anti-VEGF/Onco":"Oncology – Anti-VEGF",
        "EGFR":          "Oncology – EGFR",
        "CD38/Myeloma":  "Oncology – CD38/Myeloma",
        "Anti-TNF":      "Autoimmune – Anti-TNF",
        "IL-12/23":      "Autoimmune – IL",
        "IL-23":         "Autoimmune – IL",
        "IL-17A":        "Autoimmune – IL",
        "IL-4Rα":        "Autoimmune – IL",
        "Integrin":      "Autoimmune – Other",
        "IL-6R":         "Autoimmune – Other",
        "IL-5":          "Respiratory",
        "IL-5R":         "Respiratory",
        "IgE":           "Respiratory",
        "TSLP":          "Respiratory",
        "Anti-VEGF/Ophtho": "Ophthalmology",
        "Dual VEGF-A/Ang2": "Ophthalmology",
        "RANK-L":        "Bone/Metabolic",
        "Sclerostin":    "Bone/Metabolic",
        "CD20/MS":       "Neurology",
        "α4-integrin":   "Neurology",
        "CGRP-R":        "Migraine",
        "CGRP":          "Migraine",
        "PCSK9":         "Cardiology",
    }
    cmc["broad_class"] = cmc["drug_class"].map(CLASS_ROLLUP).fillna("Other")

    by_class = (
        cmc.groupby(["submission_year", "broad_class"])
           .size()
           .reset_index(name="filings")
    )
    pivot = by_class.pivot(index="submission_year", columns="broad_class", values="filings").fillna(0)

    # Sort columns by total filings
    col_order = pivot.sum().sort_values(ascending=False).index.tolist()
    pivot = pivot[col_order]

    pivot.to_csv(CSV_DIR / "cmc_by_class.csv")

    if PLOTLY:
        colors = px.colors.qualitative.Dark24
        fig = go.Figure()
        for i, cls in enumerate(col_order):
            fig.add_trace(go.Bar(
                x=pivot.index,
                y=pivot[cls],
                name=cls,
                marker_color=colors[i % len(colors)],
            ))
        fig.update_layout(barmode="stack")
        _dark_layout(fig, "mAb CMC Filings by Therapeutic Class (2010–2024)")
        fig.update_layout(
            yaxis_title="CMC Supplement Filings",
            xaxis_title="Year",
            legend=dict(
                font=dict(size=10),
                bgcolor=CHART_BG,
                bordercolor=CHART_GRID,
            ),
        )
        _save_chart(fig, "cmc_by_class")

    print(f"  [CMC-3] Therapeutic class breakdown: {len(col_order)} classes")
    return by_class


# ─────────────────────────────────────────────────────────────────────────────
# Output 4: Submission type breakdown
# ─────────────────────────────────────────────────────────────────────────────

def cmc_submission_types(df: pd.DataFrame) -> pd.DataFrame:
    """Breakdown of CMC filings by submission class code."""
    cmc = df[df["is_cmc"]].copy()
    cmc = cmc[cmc["submission_year"].between(2010, 2024)]

    # Clean up class code labels
    cmc["class_label"] = cmc["submission_class_code"].str.strip().replace("", "UNKNOWN")

    by_type = (
        cmc.groupby("class_label")
           .agg(
               count=("submission_date", "count"),
               pct_approved=("submission_status",
                              lambda x: (x.str.upper() == "AP").mean() * 100),
           )
           .reset_index()
           .sort_values("count", ascending=False)
    )
    by_type["pct_of_total"] = (by_type["count"] / by_type["count"].sum() * 100).round(1)

    by_type.to_csv(CSV_DIR / "cmc_submission_types.csv", index=False)

    print(f"  [CMC-4] Submission types: {len(by_type)} distinct codes, "
          f"top={by_type.iloc[0]['class_label']} ({by_type.iloc[0]['count']})")
    return by_type


# ─────────────────────────────────────────────────────────────────────────────
# Output 5: CMC activity vs Medicare volume
# ─────────────────────────────────────────────────────────────────────────────

def cmc_vs_volume(df_cmc: pd.DataFrame, master: pd.DataFrame | None) -> pd.DataFrame:
    """
    Correlate annual CMC filing counts with Medicare beneficiary volumes.
    Covers 2019–2024 where both datasets overlap.
    """
    cmc = df_cmc[df_cmc["is_cmc"]].copy()
    cmc = cmc[cmc["submission_year"].between(2019, 2024)]

    cmc_annual = (
        cmc.groupby("submission_year")
           .size()
           .reset_index(name="cmc_filings")
    )
    cmc_annual.rename(columns={"submission_year": "year"}, inplace=True)

    if master is None or master.empty:
        cmc_annual.to_csv(CSV_DIR / "cmc_vs_volume.csv", index=False)
        print("  [CMC-5] Skipped volume correlation (no master dataset)")
        return cmc_annual

    vol = (
        master[master["source"] == "Part_B"]
              .groupby("year")
              .agg(
                  total_benes=("total_beneficiaries", "sum"),
                  total_spend_bn=("total_spending_usd",
                                   lambda x: x.sum() / 1e9),
              )
              .reset_index()
    )
    vol = vol[vol["year"].between(2019, 2024)]

    merged = cmc_annual.merge(vol, on="year", how="inner")

    # Index to 2019 = 100
    if not merged.empty and 2019 in merged["year"].values:
        base = merged[merged["year"] == 2019].iloc[0]
        merged["cmc_idx"]   = merged["cmc_filings"]   / base["cmc_filings"]   * 100
        merged["benes_idx"] = merged["total_benes"]    / base["total_benes"]   * 100
        merged["spend_idx"] = merged["total_spend_bn"] / base["total_spend_bn"] * 100
    else:
        merged["cmc_idx"] = merged["benes_idx"] = merged["spend_idx"] = np.nan

    merged.to_csv(CSV_DIR / "cmc_vs_volume.csv", index=False)

    if PLOTLY and not merged.empty:
        fig = go.Figure()
        for col, label, color in [
            ("cmc_idx",   "CMC Filings (indexed)",       "#2ea043"),
            ("benes_idx", "Medicare Beneficiaries (idx)", "#79c0ff"),
            ("spend_idx", "Medicare Spend (idx)",         "#f0883e"),
        ]:
            if col in merged.columns:
                fig.add_trace(go.Scatter(
                    x=merged["year"],
                    y=merged[col],
                    name=label,
                    mode="lines+markers",
                    line=dict(width=2.5),
                    marker=dict(size=8),
                ))
        fig.add_hline(y=100, line_dash="dot", line_color=CHART_GRID)
        _dark_layout(fig, "CMC Filing Activity vs Medicare Volume Growth (2019=100)")
        fig.update_layout(
            yaxis_title="Index (2019 = 100)",
            xaxis_title="Year",
            xaxis=dict(tickmode="linear", dtick=1),
        )
        _save_chart(fig, "cmc_vs_volume")

    if not merged.empty and "cmc_idx" in merged.columns:
        corr = merged[["cmc_idx", "benes_idx"]].dropna().corr().iloc[0, 1]
        print(f"  [CMC-5] CMC vs beneficiary correlation (2019–2024): r={corr:.2f}")
    return merged


# ─────────────────────────────────────────────────────────────────────────────
# Output 6: Key findings summary
# ─────────────────────────────────────────────────────────────────────────────

def cmc_key_findings(
    df: pd.DataFrame,
    trend: pd.DataFrame,
    by_drug: pd.DataFrame,
    by_class: pd.DataFrame,
    sub_types: pd.DataFrame,
    corr_df: pd.DataFrame,
) -> str:
    """Write narrative CMC key findings to markdown."""

    cmc = df[df["is_cmc"] & df["submission_year"].between(2010, 2024)]

    total_filings = len(cmc)
    n_drugs       = cmc[cmc["generic_name"] != ""]["generic_name"].nunique()
    n_apps        = cmc["application_number"].nunique()

    peak_yr = trend.set_index("submission_year")["cmc_filings"].idxmax()
    peak_n  = trend.set_index("submission_year")["cmc_filings"].max()

    if len(trend) >= 2:
        t_start = trend.iloc[0]
        t_end   = trend.iloc[-1]
        nyrs    = t_end["submission_year"] - t_start["submission_year"]
        cagr    = (t_end["cmc_filings"] / t_start["cmc_filings"]) ** (1/nyrs) - 1 if nyrs > 0 else float("nan")
    else:
        cagr = float("nan")

    top_drugs = by_drug.head(5)
    top_cls   = (
        by_class.groupby("broad_class")["filings"].sum()
        .sort_values(ascending=False).head(4)
    ) if "broad_class" in by_class.columns else pd.Series(dtype=float)

    # Volume correlation
    corr_line = ""
    if "cmc_idx" in corr_df.columns and "benes_idx" in corr_df.columns:
        corr = corr_df[["cmc_idx", "benes_idx"]].dropna().corr().iloc[0, 1]
        corr_line = f"- **Correlation with Medicare beneficiary growth** (2019–2024): r = {corr:.2f}"

    lines = [
        "# CMC Filing Analysis: FDA BLA Supplements for mAb Biologics",
        "",
        "## Overview",
        f"- **Total CMC-related BLA supplement filings** (2010–2024): {total_filings:,}",
        f"- **Unique mAb products with CMC activity**: {n_drugs}",
        f"- **BLA applications covered**: {n_apps}",
        f"- **Peak year**: {peak_yr} ({peak_n} filings)",
        f"- **CAGR {trend.iloc[0]['submission_year']}–{trend.iloc[-1]['submission_year']}**: "
        f"{cagr*100:.1f}% p.a." if not np.isnan(cagr) else "",
        "",
        "## Top 5 Drugs by CMC Filing Activity",
    ]

    for _, row in top_drugs.iterrows():
        lines.append(
            f"  {row['generic_name']:40s}  {int(row['total_cmc_filings']):3d} filings  "
            f"(class: {row['drug_class']})"
        )

    if not top_cls.empty:
        lines += [
            "",
            "## CMC Activity by Therapeutic Class (top 4)",
        ]
        for cls, n in top_cls.items():
            lines.append(f"  {cls:40s}  {int(n):3d} filings")

    if sub_types is not None and not sub_types.empty:
        lines += [
            "",
            "## Submission Class Code Breakdown (top types)",
        ]
        for _, row in sub_types.head(6).iterrows():
            lines.append(
                f"  {row['class_label']:30s}  {int(row['count']):3d}  ({row['pct_of_total']:.1f}%)"
            )

    lines += [
        "",
        "## Sartorius Investment Thesis — CMC Angle",
        "CMC supplement filings represent actual manufacturing events:",
        "- **Prior Approval Supplements (PAS)**: major process changes — new manufacturing",
        "  sites, process scale-up, changes to critical quality attributes. Each PAS",
        "  typically involves qualification batches and validation runs, driving",
        "  bioprocessing consumables demand.",
        "- **Changes Being Effected (CBE-30/CBE-0)**: minor changes notified in advance —",
        "  often reflect continuous manufacturing optimisation (yield improvements,",
        "  raw material substitutions) consistent with commercial-scale intensification.",
        "- Rising CMC filing frequency = more manufacturing sites + more process",
        "  optimisation activity = structural demand for single-use systems, filtration,",
        "  chromatography, and process analytics (all core Sartorius product lines).",
    ]

    if corr_line:
        lines += ["", corr_line]

    lines += [
        "",
        "## Data Notes",
        "- Source: openFDA drugs@FDA API (`/drug/drugsfda.json`), BLA applications only",
        "- CMC submissions identified by exact `submission_class_code` match: `MANUF (CMC)` or `S`",
        "  (`S` = generic supplement code used in older BLA records pre-~2005)",
        "- Coverage limited to mAb brand names in the existing drug_reference mapping",
        "  (~80 products). Full FDA CMC filing universe is larger.",
        "- `submission_status_date` used as the filing date proxy (not action date)",
    ]

    text = "\n".join(lines)
    path = OUTPUT_DIR / "cmc_key_findings.md"
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w") as f:
        f.write(text)
    print(f"  [CMC-6] Key findings → {path}")
    return text


# ─────────────────────────────────────────────────────────────────────────────
# Main entry point
# ─────────────────────────────────────────────────────────────────────────────

def run_cmc_analytics(df_cmc: pd.DataFrame, master: pd.DataFrame | None = None) -> dict:
    """
    Run the full CMC analytics suite.

    Parameters
    ----------
    df_cmc  : DataFrame from fda_cmc_fetcher.fetch_cmc_filings()
    master  : Optional master dataset from the CMS pipeline for vol correlation.

    Returns
    -------
    dict with keys: trend, by_drug, by_class, sub_types, corr_df, findings
    """
    if df_cmc.empty:
        print("  WARNING: Empty CMC dataframe — skipping analytics")
        return {}

    print("\n  Running CMC analytics …")

    trend    = cmc_annual_trend(df_cmc)
    by_drug  = cmc_by_drug(df_cmc)
    by_cls   = cmc_by_class(df_cmc)
    sub_types = cmc_submission_types(df_cmc)
    corr_df  = cmc_vs_volume(df_cmc, master)
    findings = cmc_key_findings(df_cmc, trend, by_drug, by_cls, sub_types, corr_df)

    return dict(
        trend=trend,
        by_drug=by_drug,
        by_class=by_cls,
        sub_types=sub_types,
        corr_df=corr_df,
        findings=findings,
    )
