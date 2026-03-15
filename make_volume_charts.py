"""
Generate two volume charts:
  1. Absolute dose change 2021→2025 (waterfall-style horizontal bar)
  2. Growth multiple 2021→2025 (log-scale horizontal bar)
Drugs grouped and coloured by disease area.
"""

from pathlib import Path
import pandas as pd
import plotly.graph_objects as go
from config import VMP_UNITS_PER_PATIENT_YEAR, ITEMS_PER_PATIENT_YEAR

OUT = Path("outputs/charts")
OUT.mkdir(parents=True, exist_ok=True)

# ── load & compute doses ──────────────────────────────────────────────────────
annual = pd.read_parquet("outputs/processed/annual_by_ingredient.parquet")

dose_size = {
    d: VMP_UNITS_PER_PATIENT_YEAR[d] / ITEMS_PER_PATIENT_YEAR[d]
    for d in VMP_UNITS_PER_PATIENT_YEAR
    if d in ITEMS_PER_PATIENT_YEAR and ITEMS_PER_PATIENT_YEAR[d] > 0
}
annual["dose_size"] = annual["ingredient"].map(dose_size)
annual["est_doses_k"] = annual["items"] / annual["dose_size"] / 1000

d21 = annual[annual["year"] == 2021].set_index("ingredient")[["est_doses_k", "disease_area"]]
d25 = annual[annual["year"] == 2025].set_index("ingredient")[["est_doses_k", "disease_area"]]

cmp = d25.rename(columns={"est_doses_k": "doses_2025"}).join(
    d21[["est_doses_k"]].rename(columns={"est_doses_k": "doses_2021"}),
    how="left"
).fillna(0)
cmp["delta_k"]    = cmp["doses_2025"] - cmp["doses_2021"]
cmp["multiple"]   = (cmp["doses_2025"] / cmp["doses_2021"].replace(0, float("nan"))).round(2)
cmp = cmp.reset_index()

# ── colour palette ────────────────────────────────────────────────────────────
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

DISEASE_ORDER = [
    "Oncology (IO)", "Oncology (HER2)", "Oncology (CD20)", "Oncology (other)",
    "RA / Autoimmune", "IBD / Autoimmune", "Psoriasis / Derm",
    "Respiratory / Atopic", "Neurology (MS)", "Ophthalmology",
    "Osteoporosis / Bone", "Migraine", "Other",
]

DISCLAIMER = (
    "Dose volumes estimated from VMP units ÷ standard dose size. "
    "Growth multiples for new-launch drugs (2021 base = 0) are shown as '▲ new'. "
    "SCMD hospital pharmacy data; England only."
)

def da_sort_key(da):
    try:
        return DISEASE_ORDER.index(da)
    except ValueError:
        return 99

# ── sort: by disease area then by 2025 absolute volume within each group ──────
cmp["da_order"] = cmp["disease_area"].map(da_sort_key)
cmp_abs  = cmp.sort_values(["da_order", "doses_2025"], ascending=[True, True])
cmp_mult = cmp[cmp["doses_2021"] > 0].copy()
cmp_mult = cmp_mult.sort_values(["da_order", "multiple"], ascending=[True, True])

# ── shared layout helper ──────────────────────────────────────────────────────
def base_layout(title, xaxis_title, height):
    return dict(
        title=dict(text=title, font=dict(size=15), x=0.01, xanchor="left"),
        xaxis=dict(title=xaxis_title, zeroline=True, zerolinewidth=1.5,
                   zerolinecolor="#aaa"),
        yaxis=dict(tickfont=dict(size=11), automargin=True),
        plot_bgcolor="white",
        paper_bgcolor="white",
        font=dict(family="Arial, sans-serif", size=12),
        margin=dict(l=200, r=120, t=80, b=100),
        height=height,
        legend=dict(
            title=dict(text="Disease area"),
            orientation="v",
            x=1.01, y=1,
            font=dict(size=11),
        ),
        annotations=[dict(
            text=DISCLAIMER,
            xref="paper", yref="paper",
            x=0, y=-0.07,
            showarrow=False,
            font=dict(size=9, color="#666"),
            align="left",
        )],
    )

# ═══════════════════════════════════════════════════════════════════════════════
# CHART 1 — absolute change
# ═══════════════════════════════════════════════════════════════════════════════
fig1 = go.Figure()
seen_da = set()

for _, row in cmp_abs.iterrows():
    da    = row["disease_area"]
    color = COLOUR_MAP.get(da, "#999")
    show  = da not in seen_da
    seen_da.add(da)

    # label: show 2021 and 2025 flanking the bar
    if row["doses_2021"] > 0:
        label = f"  {row['doses_2025']:,.0f}k"
    else:
        label = f"  {row['doses_2025']:,.0f}k ▲new"

    fig1.add_trace(go.Bar(
        x=[row["delta_k"]],
        y=[row["ingredient"]],
        orientation="h",
        marker_color=color,
        marker_line_width=0,
        name=da,
        legendgroup=da,
        showlegend=show,
        text=[label],
        textposition="outside",
        textfont=dict(size=10),
        hovertemplate=(
            f"<b>{row['ingredient']}</b><br>"
            f"Disease area: {da}<br>"
            f"2021: {row['doses_2021']:,.0f}k doses<br>"
            f"2025: {row['doses_2025']:,.0f}k doses<br>"
            f"Change: {row['delta_k']:+,.0f}k doses<extra></extra>"
        ),
    ))

fig1.update_layout(**base_layout(
    title="NHS England — Biologic Dose Volume Change, 2021 → 2025<br>"
          "<sup>Estimated dose-administrations (thousands) | grouped by disease area</sup>",
    xaxis_title="Change in estimated dose-administrations (thousands)",
    height=max(600, len(cmp_abs) * 22 + 180),
))
fig1.update_xaxes(tickformat="+,d")
fig1.update_layout(barmode="relative")

path1 = OUT / "06_volume_absolute_change.html"
fig1.write_html(str(path1), include_plotlyjs="cdn",
                config={"displayModeBar": True, "responsive": True})
print(f"Saved: {path1}")

# ═══════════════════════════════════════════════════════════════════════════════
# CHART 2 — growth multiple (log scale)
# ═══════════════════════════════════════════════════════════════════════════════
fig2 = go.Figure()
seen_da2 = set()

# Add a reference line at 1× (no change)
for _, row in cmp_mult.iterrows():
    da    = row["disease_area"]
    color = COLOUR_MAP.get(da, "#999")
    show  = da not in seen_da2
    seen_da2.add(da)

    mult = row["multiple"]
    label = f"  {mult:.1f}×"

    fig2.add_trace(go.Bar(
        x=[mult],
        y=[row["ingredient"]],
        orientation="h",
        marker_color=color,
        marker_line_width=0,
        name=da,
        legendgroup=da,
        showlegend=show,
        text=[label],
        textposition="outside",
        textfont=dict(size=10),
        hovertemplate=(
            f"<b>{row['ingredient']}</b><br>"
            f"Disease area: {da}<br>"
            f"2021: {row['doses_2021']:,.0f}k doses<br>"
            f"2025: {row['doses_2025']:,.0f}k doses<br>"
            f"Multiple: {mult:.2f}×<extra></extra>"
        ),
    ))

# Vertical line at 1× = no change
fig2.add_vline(
    x=1.0,
    line=dict(color="#555", width=1.5, dash="dash"),
    annotation_text="1× (no change)",
    annotation_position="top",
    annotation_font=dict(size=10, color="#555"),
)

fig2.update_layout(**base_layout(
    title="NHS England — Biologic Dose Volume Growth Multiple, 2021 → 2025<br>"
          "<sup>2025 doses ÷ 2021 doses | log scale | new-launch drugs excluded (2021 base = 0)</sup>",
    xaxis_title="Growth multiple (2025 vs 2021, log scale)",
    height=max(600, len(cmp_mult) * 22 + 180),
))
fig2.update_xaxes(
    type="log",
    tickvals=[0.5, 1, 2, 5, 10, 20],
    ticktext=["0.5×", "1×", "2×", "5×", "10×", "20×"],
    range=[-0.35, 1.45],
)

path2 = OUT / "07_volume_growth_multiple.html"
fig2.write_html(str(path2), include_plotlyjs="cdn",
                config={"displayModeBar": True, "responsive": True})
print(f"Saved: {path2}")
