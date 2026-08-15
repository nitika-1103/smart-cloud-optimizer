import argparse
import json
from pathlib import Path
from typing import List

import matplotlib.pyplot as plt
import pandas as pd


def load_events(path: Path) -> pd.DataFrame:
    rows: List[dict] = []
    with path.open("r", encoding="utf-8") as f:
        for line in f:
            try:
                rows.append(json.loads(line))
            except json.JSONDecodeError:
                continue
    if not rows:
        return pd.DataFrame()
    return pd.DataFrame(rows)


def summarize(df: pd.DataFrame) -> None:
    completes = df[df["event"] == "complete"]
    if completes.empty:
        print("No completion events found.")
        return
    total = len(completes)
    sla_known = completes[completes["sla_ms"].notnull()]
    sla_hits = sla_known[sla_known["sla_hit"] == True]
    print(f"completions={total}")
    if not sla_known.empty:
        hit_rate = len(sla_hits) / len(sla_known)
        print(f"SLA evaluated={len(sla_known)} hit_rate={hit_rate:.2f}")
    if "total_ms" in completes:
        lat = completes["total_ms"].dropna().astype(float)
        if not lat.empty:
            print(f"latency p50={lat.quantile(0.50):.1f}ms p90={lat.quantile(0.90):.1f}ms p99={lat.quantile(0.99):.1f}ms")


def plot_latency(df: pd.DataFrame, out: Path | None) -> None:
    completes = df[df["event"] == "complete"]
    if completes.empty or "total_ms" not in completes:
        print("No latency data to plot.")
        return
    lat = completes["total_ms"].dropna().astype(float)
    if lat.empty:
        print("No latency data to plot.")
        return
    lat_sorted = lat.sort_values()
    cdf = (lat_sorted.rank(method="first") / len(lat_sorted)).values
    plt.figure(figsize=(6, 4))
    plt.plot(lat_sorted.values, cdf, label="latency CDF")
    plt.xlabel("End-to-end latency (ms)")
    plt.ylabel("CDF")
    plt.grid(True, alpha=0.3)
    plt.tight_layout()
    if out:
        plt.savefig(out)
        print(f"saved plot to {out}")
    else:
        plt.show()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--jobs-log", default="data/jobs.log", help="Path to jobs.log")
    parser.add_argument("--out", default=None, help="Path to save latency CDF plot (png)")
    args = parser.parse_args()

    df = load_events(Path(args.jobs_log))
    if df.empty:
        print("No events loaded.")
        return

    summarize(df)
    out_path = Path(args.out) if args.out else None
    plot_latency(df, out_path)


if __name__ == "__main__":
    main()
