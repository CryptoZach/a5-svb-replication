"""A5 Figure 1: one-page causal anatomy of the March 2023 infrastructure run.

Run from replication/data/ so svb_did_panel_hourly.csv resolves (see replication/README.md).
"""
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from pathlib import Path

FIG = Path(__file__).resolve().parent / "figures"
panel = pd.read_csv("svb_did_panel_hourly.csv", parse_dates=["timestamp"])
pc = panel[~((panel["token"] == "USDC") & (panel["price"] < 0.80))]
EVENT = pd.Timestamp("2023-03-10 21:00:00")
FDIC = pd.Timestamp("2023-03-12 22:00:00")
SILV = pd.Timestamp("2023-03-08 00:00:00")
DISCLOSURE = pd.Timestamp("2023-03-11 03:00:00")  # hourly bin containing 03:11 UTC
AMPLIFICATION = pd.Timestamp("2023-03-11 15:00:00")  # inside the March 11 window the PSM cap bound
FLOOR = 0.922  # 1 - 0.078 zero-recovery reserve floor
win = pc[
    (pc["timestamp"] >= EVENT - pd.Timedelta(hours=72))
    & (pc["timestamp"] <= EVENT + pd.Timedelta(hours=72))
]
t0, t1 = win["timestamp"].min(), win["timestamp"].max()
HOUR = pd.Timedelta(hours=1)

fig, ax = plt.subplots(figsize=(12.0, 6.8))
fig.subplots_adjust(left=0.07, right=0.985, top=0.925, bottom=0.12)
fig.suptitle("Figure 1. Causal anatomy of an infrastructure run", fontsize=13, y=0.975)

styles = {
    "USDC": ("navy", 1.9, "-"),
    "USDT": ("seagreen", 1.15, "-"),
    "DAI": ("indianred", 1.15, "--"),
    "FRAX": ("darkorange", 1.0, ":"),
}
for tok, (c, lw, ls) in styles.items():
    d = win[win["token"] == tok].sort_values("timestamp")
    if len(d):
        ax.plot(d["timestamp"], d["price"], color=c, lw=lw, ls=ls, label=tok, gid=f"series.{tok}")

ax.axhline(1.0, color="gray", lw=0.6)
ax.axhline(FLOOR, color="0.35", lw=0.9, ls="-.", label="Zero-recovery floor (~$0.92)")
ax.axvline(SILV, color="purple", ls="--", lw=0.75, alpha=0.85, gid="ref.silvergate")
ax.axvline(EVENT, color="firebrick", ls="--", lw=0.85, alpha=0.7, gid="ref.onset")
ax.axvline(DISCLOSURE, color="darkred", ls="-", lw=1.3)
ax.axvline(FDIC, color="darkgreen", ls="-", lw=1.3)

# Every label sits beside the thing it names. The two event-line notes touch their own dashed lines; each stage
# callout sits in open space next to its point, with a short arrow ending ON the USDC path at the stage's hour (for
# the trigger and the recovery, where the disclosure and backstop lines cross it). Until 2026-10-30 the callouts
# sat in a band above the chart with long arrows crossing it, and the notes stood hours away from their lines. The
# two notes share one height in the quiet pre-drop band, clear of the legend in the lower-left corner.
note = dict(boxstyle="round,pad=0.22", facecolor="white", edgecolor="0.75", alpha=0.96)
ax.text(SILV + 1.5 * HOUR, 0.941, "Silvergate\n(no reserve channel)", fontsize=8, color="purple",
        ha="left", va="center", bbox=note, gid="note.silvergate")
ax.text(EVENT - 1.5 * HOUR, 0.941, "Market onset\n(Mar 10 21:00 UTC)", fontsize=8, color="firebrick",
        ha="right", va="center", bbox=note, gid="note.onset")

usdc_path = win[win["token"] == "USDC"].set_index("timestamp")["price"]
callout = dict(boxstyle="round,pad=0.45", facecolor="white", edgecolor="0.55", alpha=0.97)
stages = [  # (key, stage hour, box anchor (time, price), horizontal alignment, colour, label)
    ("trigger", DISCLOSURE, (EVENT - 2 * HOUR, 0.977), "right", "darkred", "1. Trigger\n(exposure disclosure)"),
    ("amplification", AMPLIFICATION, (AMPLIFICATION, 0.878), "center", "saddlebrown",
     "2. Amplification\n(gated redeem + PSM)"),
    ("recovery", FDIC, (FDIC + 11 * HOUR, 0.955), "center", "darkgreen", "3. Recovery\n(federal backstop)"),
]
for key, x_event, (box_x, box_y), ha, color, label in stages:
    ax.annotate(
        label,
        xy=(x_event, float(usdc_path.loc[x_event])),
        xytext=(box_x, box_y),
        fontsize=9.5,
        color=color,
        ha=ha,
        va="center",
        bbox=callout,
        zorder=6,
        gid=f"callout.{key}.USDC",  # the arrow ends on series.USDC
        arrowprops=dict(arrowstyle="-|>", mutation_scale=16, color=color, lw=1.3, shrinkA=0, shrinkB=1),
    )

ax.set_ylabel("Price (USD)")
ax.set_ylim(0.860, 1.012)
ax.set_xlim(t0, t1)
# The lower-left corner is empty of data (every path sits near $1 before the drop); the legend draws above the
# foot of the Silvergate line that crosses it.
ax.legend(fontsize=8, ncol=2, loc="lower left", framealpha=0.95).set_zorder(7)
for label in ax.get_xticklabels():
    label.set_rotation(25)
    label.set_ha("right")

out = FIG / "fig1_price_paths.png"
fig.savefig(out, dpi=150, bbox_inches="tight", pad_inches=0.35)
plt.close()
usdc_min = round(win[win.token == "USDC"]["price"].min(), 4)
print(f"wrote {out.name}; USDC min in window: {usdc_min}")
