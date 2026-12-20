"""Regenerate the three noriben charts from the two source tables in the weeknote."""

from pathlib import Path
import re

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt


bundle = Path(__file__).resolve().parents[2] / "content/weeknotes/2026/12-14"
article = (bundle / "index.md").read_text(encoding="utf-8")
plt.rcParams.update({"font.family": "Noto Sans CJK JP", "font.size": 12})
charts = [
    ("noriben-nominal.webp", "名目のり弁指数", "1 個の税込価格（円）", [300, 400, 500, 600, 700]),
    ("noriben-real.webp", "実質のり弁指数（参考値）", "100 kcal 当たりの税込価格（円）", [40, 60, 80, 100]),
    ("noriben-purchasing-power.webp", "のり弁購買力指数", "新潟県の最低賃金 1 時間分で買える個数（個）", [1.5, 2.0, 2.5, 3.0]),
]
axes = []
for filename, title, unit, ticks in charts:
    fig, ax = plt.subplots(figsize=(7.7, 3.4))
    fig.subplots_adjust(left=.10, right=.87, top=.71, bottom=.13)
    fig.text(.05, .90, title, fontsize=17, weight="bold")
    ax.set_title(unit, loc="left", fontsize=12, pad=10)
    ax.set_yticks(ticks)
    pad = (ticks[-1] - ticks[0]) * .05
    ax.set_ylim(ticks[0] - pad, ticks[-1] + pad)
    ax.set_xticks(range(2017, 2027))
    ax.ticklabel_format(axis="x", useOffset=False)
    ax.set_xlim(2016.85, 2026.15)
    ax.set_axisbelow(True)
    ax.grid(axis="y", color="#d8dedd", linewidth=.8)
    ax.spines[:].set_visible(False)
    ax.tick_params(length=0, pad=5, labelsize=11, colors="#35413f")
    axes.append(ax)

for chain, color, marker in [
    ("ほっともっと", "#176c58", "o"),
    ("ローソン", "#3457a1", "s"),
]:
    table = article.split(f"<summary>{chain}の計算に使った数字と出典</summary>")[1]
    table = table.split("</details>")[0]
    years, prices, quantities, unit_prices = [], [], [], []
    for row in table.splitlines():
        if not re.match(r"^\| \d{4}/", row):
            continue
        date, price, kcal, wage, _ = [cell.strip() for cell in row.strip("|").split("|")]
        years.append(int(date[:4]))
        prices.append(int(price))
        quantities.append(int(wage.replace(",", "")) / int(price))
        unit_prices.append(float("nan") if kcal == "—" else 100 * int(price) / int(kcal))

    for ax, values, fmt in zip(axes, (prices, unit_prices, quantities), (".0f", ".1f", ".2f")):
        ax.plot(years, values, color=color, marker=marker, linewidth=2, markersize=5, label=chain)
        ax.annotate(format(values[-1], fmt), (years[-1], values[-1]), xytext=(8, 0),
                    textcoords="offset points", va="center", color=color, weight="bold")

for ax, (filename, _, _, _) in zip(axes, charts):
    fig = ax.figure
    fig.legend(*ax.get_legend_handles_labels(), loc="upper right", ncol=2, frameon=False)
    fig.savefig(bundle / filename, dpi=180, pil_kwargs={"lossless": True})
    plt.close(fig)
