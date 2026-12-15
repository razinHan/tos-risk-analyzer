"""Retrieval evaluation figures, from one or more retrieval summary CSV files.

  python -m eval.plot_retrieval eval/results/retrieval_summary_lexical-gemini-hybrid_<stamp>.csv
  python -m eval.plot_retrieval                    # uses the newest summary in eval/results

Writes two PNG files next to the first CSV:
  retrieval_curve.png      recall vs the share of each document retrieved per category, one line
                           per method (each point is a k; the dashed line is what random chunks
                           of the same size would find, so distance above it = retrieval quality)
  retrieval_categories.png recall per category at one k (default 5), one bar per method
"""
from __future__ import annotations

import argparse
import csv
import sys
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from core.taxonomy import BY_ID, MEASURED_IDS  # noqa: E402

RESULTS = Path(__file__).resolve().parent / "results"


def _label(row: dict) -> str:
    name = row["embedder"].replace("gemini-gemini-embedding-001-768", "Gemini").replace("lexical-8192", "Keyword")
    name = name.replace("hybrid(lexical+gemini)", "Hybrid (keyword + Gemini)").replace("hybrid(lexical+local)", "Hybrid (keyword + local)")
    name = name.replace("local-BAAI/bge-small-en-v1.5", "Local (bge-small)")
    return f"{name}, {row['chunk_tokens']} tokens, {float(row['overlap']):.0%} overlap"


def load(paths: list[Path]) -> list[dict]:
    rows = []
    for path in paths:
        with path.open(encoding="utf-8") as f:
            rows += list(csv.DictReader(f))
    return rows


def plot_curve(rows: list[dict], out: Path) -> None:
    import matplotlib.pyplot as plt

    series = defaultdict(list)
    for r in rows:
        x = r.get("random_baseline") or r["mean_coverage"]  # older CSVs have no per-category baseline
        series[_label(r)].append((float(x) * 100, float(r["micro_recall"]) * 100, int(r["k"])))
    fig, ax = plt.subplots(figsize=(7.5, 5))
    ax.plot([0, 100], [0, 100], linestyle="--", color="grey", linewidth=1, label="Random chunks (reference)")
    for label, points in sorted(series.items()):
        points.sort()
        line, = ax.plot([p[0] for p in points], [p[1] for p in points], marker="o", label=label)
        for x, y, k in points:
            ax.annotate(f"k={k}", (x, y), textcoords="offset points", xytext=(4, -10), fontsize=7, color=line.get_color())
    ax.set_xlabel("Share of the document retrieved per category (%) = recall of random chunks")
    ax.set_ylabel("Expert-flagged unfair sentences retrieved (micro recall, %)")
    ax.set_title("Retrieval recall vs random chunks of the same size (CLAUDETTE, 25 English ToS)")
    ax.set_xlim(0, 100)
    ax.set_ylim(0, 100)
    ax.grid(alpha=0.3)
    ax.legend(fontsize=8, loc="lower right")
    fig.tight_layout()
    fig.savefig(out, dpi=200)
    print(f"Wrote {out}")


def plot_categories(rows: list[dict], k: int, out: Path) -> None:
    import matplotlib.pyplot as plt

    chosen = [r for r in rows if int(r["k"]) == k]
    if not chosen:
        print(f"No rows with k={k}; skipping the category chart.")
        return
    cats = [c for c in MEASURED_IDS if any(r.get(f"recall_{c}") for r in chosen)]
    width = 0.8 / len(chosen)
    fig, ax = plt.subplots(figsize=(9, 4.8))
    for i, r in enumerate(chosen):
        values = [float(r.get(f"recall_{c}") or 0) * 100 for c in cats]
        ax.bar([x + i * width for x in range(len(cats))], values, width, label=_label(r))
    ax.set_xticks([x + width * (len(chosen) - 1) / 2 for x in range(len(cats))])
    ax.set_xticklabels([BY_ID[c].name for c in cats], rotation=30, ha="right", fontsize=8)
    ax.set_ylabel(f"Recall at k={k} (%)")
    ax.set_ylim(0, 100)
    ax.set_title(f"Recall per unfair-clause category at k={k}")
    ax.grid(axis="y", alpha=0.3)
    ax.legend(fontsize=8)
    fig.tight_layout()
    fig.savefig(out, dpi=200)
    print(f"Wrote {out}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("csv", nargs="*", type=Path)
    parser.add_argument("--k", type=int, default=5, help="k for the per-category chart")
    args = parser.parse_args()
    paths = args.csv or sorted(RESULTS.glob("retrieval_summary_*.csv"), key=lambda p: p.stat().st_mtime)[-1:]
    if not paths:
        sys.exit("No summary CSV found. Run python -m eval.run_retrieval first.")
    rows = load(paths)
    folder = paths[0].parent
    plot_curve(rows, folder / "retrieval_curve.png")
    plot_categories(rows, args.k, folder / "retrieval_categories.png")


if __name__ == "__main__":
    main()
