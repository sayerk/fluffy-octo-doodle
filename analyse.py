"""
Generate all analytical outputs from processed SCMD biologic data.

Outputs written to outputs/:
  tables/
    top30_by_spend_<year>.csv
    disease_area_annual.csv
    biosimilar_case_studies.csv
    fastest_growing_volume.csv
    fastest_growing_cost.csv
    full_export.csv
  charts/
    01_stacked_spend_by_disease_area.html
    02_total_volume_vs_cost.html
    03_biosimilar_<drug>.html  (one per case-study drug)
    04_top10_growth_volume.html
    05_top10_growth_cost.html

Run:
    python analyse.py
"""

import logging
from pathlib import Path

import pandas as pd
import plotly.graph_objects as go
import plotly.express as px
from plotly.subplots import make_subplots

from config import (
    BIOSIMILAR_ENTRY_DATES,
    DISEASE_AREA_MAP,
    OUTPUT_DIR,
)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    datefmt="%H:%M:%S",
)
log = logging.getLogger(__name__)

PROCESSED_DIR = Path(OUTPUT_DIR) / "processed"
TABLES_DIR    = Path(OUTPUT_DIR) / "tables"
CHARTS_DIR    = Path(OUTPUT_DIR) / "charts"

BIOSIMILAR_CASE_STUDIES = ["adalimumab", "rituximab", "trastuzumab", "infliximab", "bevacizumab"]

DISEASE_AREA_ORDER = [
    "Oncology (IO)",
    "Oncology (HER2)",
    "Oncology (CD20)",
    "Oncology (other)",
    "RA / Autoimmune",
    "IBD / Autoimmune",
    "Psoriasis / Derm",
    "Respiratory / Atopic",
    "Neurology (MS)",
    "Ophthalmology",
    "Osteoporosis / Bone",
    "Migraine",
    "Other",
]

COLOUR_MAP = {
    "Oncology (IO)":          "#1f77b4",
    "Oncology (HER2)":        "#4a90d9",
    "Oncology (CD20)":        "#7fc3e8",
    "Oncology (other)":       "#aec7e8",
    "RA / Autoimmune":        "#d62728",
    "IBD / Autoimmune":       "#ff7f0e",
    "Psoriasis / Derm":       "#e377c2",
    "Respiratory / Atopic":   "#9467bd",
    "Neurology (MS)":         "#8c564b",
    "Ophthalmology":          "#2ca02c",
    "Osteoporosis / Bone":    "#98df8a",
    "Migraine":               "#bcbd22",
    "Other":                  "#7f7f7f",
}


# ---------------------------------------------------------------------------
# Loaders
# ---------------------------------------------------------------------------

def load_data():
    monthly  = pd.read_parquet(PROCESSED_DIR / "monthly_by_ingredient.parquet")
    quarterly = pd.read_parquet(PROCESSED_DIR / "quarterly_by_ingredient.parquet")
    annual   = pd.read_parquet(PROCESSED_DIR / "annual_by_ingredient.parquet")

    # Ensure period column in quarterly (first month of the quarter)
    if "period" not in quarterly.columns:
        q_month = (quarterly["quarter"] - 1) * 3 + 1
        quarterly["period"] = pd.to_datetime(
            quarterly["year"].astype(str)
            + "-"
            + q_month.astype(str).str.zfill(2)
            + "-01"
        )
    return monthly, quarterly, annual


# ---------------------------------------------------------------------------
# Output 1: Top 30 biologics by spend (latest full year)
# ---------------------------------------------------------------------------

def output_top30(annual: pd.DataFrame, out_dir: Path):
    latest_year = int(annual["year"].max())
    df = annual[annual["year"] == latest_year].copy()

    df = df.sort_values("indicative_cost_gbp", ascending=False).head(30)
    df["indicative_cost_gbp_m"] = (df["indicative_cost_gbp"] / 1e6).round(2)
    df["biosimilar_yn"] = df["biosimilar_flag"].map({True: "Y", False: "N"})

    out = df[[
        "ingredient", "brand_name", "disease_area",
        "items", "indicative_cost_gbp_m",
        "items_yoy_pct", "cost_yoy_pct",
        "biosimilar_yn", "est_patients",
    ]].copy()
    out.columns = [
        "Drug (ingredient)", "Brand / biosimilar", "Disease area",
        "Annual items", "Annual indicative cost (£m)",
        "Items YoY %", "Cost YoY %",
        "Biosimilar available", "Est. patients treated",
    ]

    path = out_dir / f"top30_by_spend_{latest_year}.csv"
    out.to_csv(path, index=False)
    log.info("Saved: %s", path)
    return out


# ---------------------------------------------------------------------------
# Output 2: Disease area summary (annual)
# ---------------------------------------------------------------------------

def output_disease_area_summary(annual: pd.DataFrame, out_dir: Path):
    da = (
        annual.groupby(["disease_area", "year"])
        .agg(
            items=("items", "sum"),
            indicative_cost_gbp=("indicative_cost_gbp", "sum"),
        )
        .reset_index()
    )
    da["indicative_cost_gbp_m"] = (da["indicative_cost_gbp"] / 1e6).round(2)

    path = out_dir / "disease_area_annual.csv"
    da.to_csv(path, index=False)
    log.info("Saved: %s", path)
    return da


# ---------------------------------------------------------------------------
# Output 3: Biosimilar case studies data
# ---------------------------------------------------------------------------

def output_biosimilar_case_studies_data(monthly: pd.DataFrame, out_dir: Path):
    rows = []
    for drug in BIOSIMILAR_CASE_STUDIES:
        df = monthly[monthly["ingredient"] == drug].copy()
        if df.empty:
            log.warning("No data for biosimilar case study drug: %s", drug)
            continue

        entry_date = BIOSIMILAR_ENTRY_DATES.get(drug)
        df = df.sort_values("period")
        if entry_date:
            df["biosimilar_period"] = df["period"] >= pd.to_datetime(entry_date)
        else:
            df["biosimilar_period"] = False

        # Pre/post metrics
        for period_label, mask in [("pre", ~df["biosimilar_period"]),
                                    ("post", df["biosimilar_period"])]:
            sub = df[mask]
            if len(sub) < 3:
                continue
            months = len(sub)
            total_items = sub["items"].sum()
            total_cost  = sub["indicative_cost_gbp"].sum()
            avg_cpi     = (sub["cost_per_item"].dropna().mean())
            rows.append({
                "drug":          drug,
                "period":        period_label,
                "months":        months,
                "total_items":   total_items,
                "total_cost_gbp": total_cost,
                "avg_cost_per_item": round(avg_cpi, 2) if pd.notna(avg_cpi) else None,
                "biosimilar_entry": entry_date,
            })

    cs = pd.DataFrame(rows)
    path = out_dir / "biosimilar_case_studies.csv"
    cs.to_csv(path, index=False)
    log.info("Saved: %s", path)
    return cs


# ---------------------------------------------------------------------------
# Output 4: Fastest growing drugs (last 12m vs prior 12m)
# ---------------------------------------------------------------------------

def output_growth_drugs(monthly: pd.DataFrame, out_dir: Path):
    monthly = monthly.copy()
    monthly = monthly.sort_values("period")

    latest  = monthly["period"].max()
    cut12   = latest - pd.DateOffset(months=12)
    cut24   = latest - pd.DateOffset(months=24)

    recent = monthly[monthly["period"] > cut12].groupby("ingredient").agg(
        items_recent=("items", "sum"),
        cost_recent=("indicative_cost_gbp", "sum"),
    )
    prior = monthly[(monthly["period"] > cut24) & (monthly["period"] <= cut12)].groupby("ingredient").agg(
        items_prior=("items", "sum"),
        cost_prior=("indicative_cost_gbp", "sum"),
    )

    growth = recent.join(prior, how="inner")
    growth["items_growth_pct"] = (
        (growth["items_recent"] - growth["items_prior"]) / growth["items_prior"].replace(0, pd.NA) * 100
    ).round(1)
    growth["cost_growth_pct"] = (
        (growth["cost_recent"] - growth["cost_prior"]) / growth["cost_prior"].replace(0, pd.NA) * 100
    ).round(1)

    top10_vol  = growth.nlargest(10, "items_growth_pct")[["items_recent", "items_prior", "items_growth_pct"]]
    top10_cost = growth.nlargest(10, "cost_growth_pct")[["cost_recent", "cost_prior", "cost_growth_pct"]]

    top10_vol.to_csv(out_dir / "fastest_growing_volume.csv")
    top10_cost.to_csv(out_dir / "fastest_growing_cost.csv")
    log.info("Saved growth tables")
    return top10_vol, top10_cost


# ---------------------------------------------------------------------------
# Output 6: Full export CSV
# ---------------------------------------------------------------------------

def output_full_export(monthly: pd.DataFrame, out_dir: Path):
    cols = [
        "ingredient", "brand_name", "disease_area",
        "year", "quarter", "month", "period",
        "items", "indicative_cost_gbp", "cost_per_item",
        "biosimilar_flag", "biosimilar_entry", "est_patients",
    ]
    present = [c for c in cols if c in monthly.columns]
    out = monthly[present].copy()
    out["period"] = out["period"].dt.strftime("%Y-%m")
    out["biosimilar_flag"] = out["biosimilar_flag"].map({True: "Y", False: "N"})

    path = out_dir / "full_export.csv"
    out.to_csv(path, index=False)
    log.info("Saved full export: %s (%d rows)", path, len(out))
    return out


# ---------------------------------------------------------------------------
# Chart helpers
# ---------------------------------------------------------------------------

PLOTLY_CONFIG = {"displayModeBar": True, "responsive": True}

DISCLAIMER = (
    "<b>Note:</b> Indicative costs are based on published list prices and do NOT "
    "reflect actual NHS prices (confidential discounts, VPAG rebates ~20–25%, "
    "and biosimilar framework agreements are excluded). "
    "Volume trends are reliable; absolute cost figures should be treated as upper bounds."
)


def save_chart(fig: go.Figure, path: Path, title: str = ""):
    fig.update_layout(
        template="plotly_white",
        font=dict(family="Arial, sans-serif", size=12),
        margin=dict(l=60, r=30, t=70, b=80),
        annotations=[
            dict(
                text=DISCLAIMER,
                xref="paper", yref="paper",
                x=0, y=-0.12,
                showarrow=False,
                font=dict(size=9, color="#666"),
                align="left",
            )
        ],
    )
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.write_html(str(path), config=PLOTLY_CONFIG, include_plotlyjs="cdn")
    log.info("Saved chart: %s", path)


# ---------------------------------------------------------------------------
# Chart 1: Stacked spend by disease area (quarterly)
# ---------------------------------------------------------------------------

def chart_stacked_spend(quarterly: pd.DataFrame, out_dir: Path):
    da_q = (
        quarterly.groupby(["disease_area", "year", "quarter"])
        .agg(indicative_cost_gbp=("indicative_cost_gbp", "sum"), items=("items", "sum"))
        .reset_index()
    )
    da_q["period_label"] = (
        da_q["year"].astype(str) + " Q" + da_q["quarter"].astype(str)
    )
    da_q["cost_m"] = da_q["indicative_cost_gbp"] / 1e6

    # Create period order
    periods = sorted(da_q["period_label"].unique())
    da_q["period_order"] = da_q["period_label"].map({p: i for i, p in enumerate(periods)})
    da_q = da_q.sort_values("period_order")

    fig = make_subplots(specs=[[{"secondary_y": True}]])

    for da in DISEASE_AREA_ORDER:
        sub = da_q[da_q["disease_area"] == da]
        if sub.empty:
            continue
        fig.add_trace(
            go.Bar(
                name=da,
                x=sub["period_label"],
                y=sub["cost_m"],
                marker_color=COLOUR_MAP.get(da, "#999"),
                hovertemplate=f"<b>{da}</b><br>%{{x}}<br>£%{{y:.1f}}m<extra></extra>",
            ),
            secondary_y=False,
        )

    # Total items on secondary y
    total_items_q = (
        da_q.groupby("period_label")
        .agg(items=("items", "sum"), period_order=("period_order", "first"))
        .reset_index()
        .sort_values("period_order")
    )
    fig.add_trace(
        go.Scatter(
            name="Total items (RHS)",
            x=total_items_q["period_label"],
            y=total_items_q["items"] / 1e6,
            mode="lines+markers",
            line=dict(color="black", width=2, dash="dash"),
            marker=dict(size=4),
            hovertemplate="Total items: %{y:.2f}M<extra></extra>",
        ),
        secondary_y=True,
    )

    fig.update_layout(
        title="NHS England Biologic Spend by Disease Area (Quarterly)<br>"
              "<sup>Indicative cost (list price) — England only</sup>",
        barmode="stack",
        xaxis=dict(title="Quarter", tickangle=-45),
        legend=dict(orientation="v", x=1.08, y=1),
        height=580,
    )
    fig.update_yaxes(title_text="Indicative cost (£m)", secondary_y=False)
    fig.update_yaxes(title_text="Total items (millions)", secondary_y=True)

    save_chart(fig, out_dir / "01_stacked_spend_by_disease_area.html",
               "Stacked spend by disease area")


# ---------------------------------------------------------------------------
# Chart 2: Total volume vs cost (annual) — showing biosimilar divergence
# ---------------------------------------------------------------------------

def chart_volume_vs_cost(annual: pd.DataFrame, out_dir: Path):
    total = (
        annual.groupby("year")
        .agg(items=("items", "sum"), indicative_cost_gbp=("indicative_cost_gbp", "sum"))
        .reset_index()
    )
    total["cost_m"] = total["indicative_cost_gbp"] / 1e6
    total["items_m"] = total["items"] / 1e6

    # Normalise to first year = 100
    base_items = total.iloc[0]["items_m"]
    base_cost  = total.iloc[0]["cost_m"]
    total["items_idx"] = (total["items_m"] / base_items * 100).round(1)
    total["cost_idx"]  = (total["cost_m"]  / base_cost  * 100).round(1)

    fig = make_subplots(specs=[[{"secondary_y": True}]])

    fig.add_trace(
        go.Bar(
            name="Indicative cost (£m)",
            x=total["year"],
            y=total["cost_m"],
            marker_color="#1f77b4",
            opacity=0.7,
            hovertemplate="Year: %{x}<br>Cost: £%{y:.0f}m<extra></extra>",
        ),
        secondary_y=False,
    )
    fig.add_trace(
        go.Scatter(
            name="Total items (RHS)",
            x=total["year"],
            y=total["items_m"],
            mode="lines+markers",
            line=dict(color="#d62728", width=2),
            marker=dict(size=6),
            hovertemplate="Year: %{x}<br>Items: %{y:.1f}M<extra></extra>",
        ),
        secondary_y=True,
    )

    fig.update_layout(
        title="NHS England Total Biologic Spend vs Volume (Annual)<br>"
              "<sup>Divergence = biosimilar price erosion expanding volume</sup>",
        xaxis=dict(title="Year", dtick=1),
        height=480,
    )
    fig.update_yaxes(title_text="Indicative cost (£m)", secondary_y=False)
    fig.update_yaxes(title_text="Total items (millions)", secondary_y=True)

    save_chart(fig, out_dir / "02_total_volume_vs_cost.html", "Volume vs cost")


# ---------------------------------------------------------------------------
# Chart 3: Biosimilar case study charts
# ---------------------------------------------------------------------------

def chart_biosimilar_case_study(monthly: pd.DataFrame, drug: str, out_dir: Path):
    df = monthly[monthly["ingredient"] == drug].copy()
    if df.empty:
        log.warning("No data for %s — skipping biosimilar chart", drug)
        return

    df = df.sort_values("period")
    monthly_agg = (
        df.groupby("period")
        .agg(items=("items", "sum"), indicative_cost_gbp=("indicative_cost_gbp", "sum"))
        .reset_index()
    )
    monthly_agg["cost_m"] = monthly_agg["indicative_cost_gbp"] / 1e6
    monthly_agg["cost_per_item"] = (
        monthly_agg["indicative_cost_gbp"] / monthly_agg["items"].replace(0, pd.NA)
    ).round(2)

    entry_date_str = BIOSIMILAR_ENTRY_DATES.get(drug)
    entry_date = pd.to_datetime(entry_date_str) if entry_date_str else None

    fig = make_subplots(
        rows=2, cols=1,
        subplot_titles=["Monthly items dispensed", "Indicative cost per item (£)"],
        shared_xaxes=True,
        vertical_spacing=0.12,
    )

    fig.add_trace(
        go.Scatter(
            name="Items",
            x=monthly_agg["period"],
            y=monthly_agg["items"],
            mode="lines",
            line=dict(color="#1f77b4", width=2),
            hovertemplate="%{x|%b %Y}<br>Items: %{y:,.0f}<extra></extra>",
        ),
        row=1, col=1,
    )
    fig.add_trace(
        go.Scatter(
            name="Cost per item (£)",
            x=monthly_agg["period"],
            y=monthly_agg["cost_per_item"],
            mode="lines",
            line=dict(color="#d62728", width=2),
            hovertemplate="%{x|%b %Y}<br>£%{y:,.2f}<extra></extra>",
        ),
        row=2, col=1,
    )

    if entry_date:
        for row in [1, 2]:
            fig.add_vline(
                x=entry_date.timestamp() * 1000,
                line=dict(color="#2ca02c", width=2, dash="dash"),
                row=row, col=1,
                annotation_text=f"Biosimilar entry<br>{entry_date_str}",
                annotation_position="top left",
                annotation_font_color="#2ca02c",
            )

    fig.update_layout(
        title=f"{drug.title()} — Volume & Price Trend with Biosimilar Entry<br>"
              "<sup>NHS England SCMD data; indicative list prices</sup>",
        height=580,
        showlegend=False,
    )
    fig.update_yaxes(title_text="Items dispensed", row=1, col=1)
    fig.update_yaxes(title_text="£ per item", row=2, col=1)

    save_chart(fig, out_dir / f"03_biosimilar_{drug}.html", f"Biosimilar case study: {drug}")


# ---------------------------------------------------------------------------
# Chart 4 & 5: Top 10 fastest-growing drugs
# ---------------------------------------------------------------------------

def chart_growth_drugs(top10_vol: pd.DataFrame, top10_cost: pd.DataFrame,
                       monthly: pd.DataFrame, out_dir: Path):
    latest = monthly["period"].max()
    cut12  = latest - pd.DateOffset(months=12)

    # Get disease area for each ingredient
    da_map = monthly[["ingredient", "disease_area"]].drop_duplicates().set_index("ingredient")["disease_area"].to_dict()

    # Volume chart
    v = top10_vol.reset_index().copy()
    v["disease_area"] = v["ingredient"].map(da_map).fillna("Other")
    v = v.sort_values("items_growth_pct")

    fig_v = go.Figure(go.Bar(
        x=v["items_growth_pct"],
        y=v["ingredient"],
        orientation="h",
        marker_color=[COLOUR_MAP.get(da, "#999") for da in v["disease_area"]],
        text=v["items_growth_pct"].map(lambda x: f"+{x:.0f}%" if x > 0 else f"{x:.0f}%"),
        textposition="outside",
        hovertemplate="<b>%{y}</b><br>Growth: %{x:.1f}%<extra></extra>",
    ))
    fig_v.update_layout(
        title=f"Top 10 Fastest-Growing Biologics by Volume<br>"
              f"<sup>Last 12 months vs prior 12 months (to {latest.strftime('%b %Y')})</sup>",
        xaxis=dict(title="Item volume growth (%)"),
        height=430,
    )
    save_chart(fig_v, out_dir / "04_top10_growth_volume.html")

    # Cost chart
    c = top10_cost.reset_index().copy()
    c["disease_area"] = c["ingredient"].map(da_map).fillna("Other")
    c = c.sort_values("cost_growth_pct")

    fig_c = go.Figure(go.Bar(
        x=c["cost_growth_pct"],
        y=c["ingredient"],
        orientation="h",
        marker_color=[COLOUR_MAP.get(da, "#999") for da in c["disease_area"]],
        text=c["cost_growth_pct"].map(lambda x: f"+{x:.0f}%" if x > 0 else f"{x:.0f}%"),
        textposition="outside",
        hovertemplate="<b>%{y}</b><br>Growth: %{x:.1f}%<extra></extra>",
    ))
    fig_c.update_layout(
        title=f"Top 10 Fastest-Growing Biologics by Indicative Cost<br>"
              f"<sup>Last 12 months vs prior 12 months (to {latest.strftime('%b %Y')})</sup>",
        xaxis=dict(title="Indicative cost growth (%)"),
        height=430,
    )
    save_chart(fig_c, out_dir / "05_top10_growth_cost.html")


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def run():
    if not (PROCESSED_DIR / "monthly_by_ingredient.parquet").exists():
        log.error("Processed data not found — run process_data.py first")
        return

    TABLES_DIR.mkdir(parents=True, exist_ok=True)
    CHARTS_DIR.mkdir(parents=True, exist_ok=True)

    log.info("Loading processed data …")
    monthly, quarterly, annual = load_data()

    log.info("=== Output 1: Top 30 by spend ===")
    output_top30(annual, TABLES_DIR)

    log.info("=== Output 2: Disease area summary ===")
    da_summary = output_disease_area_summary(annual, TABLES_DIR)

    log.info("=== Output 3: Biosimilar case studies ===")
    output_biosimilar_case_studies_data(monthly, TABLES_DIR)

    log.info("=== Output 4: Growth drugs ===")
    top10_vol, top10_cost = output_growth_drugs(monthly, TABLES_DIR)

    log.info("=== Output 5: Full export ===")
    output_full_export(monthly, TABLES_DIR)

    log.info("=== Chart 1: Stacked spend by disease area ===")
    chart_stacked_spend(quarterly, CHARTS_DIR)

    log.info("=== Chart 2: Volume vs cost ===")
    chart_volume_vs_cost(annual, CHARTS_DIR)

    log.info("=== Charts 3: Biosimilar case studies ===")
    for drug in BIOSIMILAR_CASE_STUDIES:
        chart_biosimilar_case_study(monthly, drug, CHARTS_DIR)

    log.info("=== Charts 4 & 5: Growth drugs ===")
    chart_growth_drugs(top10_vol, top10_cost, monthly, CHARTS_DIR)

    log.info("All outputs complete. See outputs/tables/ and outputs/charts/")


if __name__ == "__main__":
    run()
