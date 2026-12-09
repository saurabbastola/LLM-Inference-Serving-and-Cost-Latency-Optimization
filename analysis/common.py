"""Paths and plot style shared by the analysis scripts."""

import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "Results" / "raw"
FIGS = ROOT / "Results" / "figures"
sys.path.insert(0, str(ROOT))  # so `python analysis/x.py` can import benchmarks/ and engine/

# Validated categorical order (blue, orange, aqua pass all-pairs CVD checks); colour follows the entity.
COLORS = {"baseline": "#257de0", "int8": "#f47230", "semantic_cache": "#00b894"}
LABELS = {"baseline": "FP32 baseline", "int8": "INT8 dynamic", "semantic_cache": "Semantic cache"}
INK, INK2, GRID = "#191919", "#666666", "#e6e6e6"

plt.rcParams.update({
    "figure.dpi": 110, "savefig.dpi": 200, "savefig.bbox": "tight",
    "font.size": 10, "axes.titlesize": 11, "axes.titleweight": "bold", "axes.titlelocation": "left",
    "axes.edgecolor": INK2, "axes.labelcolor": INK, "xtick.color": INK2, "ytick.color": INK2,
    "axes.spines.top": False, "axes.spines.right": False,
    "axes.grid": True, "grid.color": GRID, "grid.linewidth": 0.8, "axes.axisbelow": True,
    "lines.linewidth": 2, "legend.frameon": False,
})


def save(fig, name: str) -> Path:
    FIGS.mkdir(parents=True, exist_ok=True)
    path = FIGS / name
    fig.savefig(path, facecolor="white")
    plt.close(fig)
    print(f"saved {path.relative_to(ROOT)}")
    return path
