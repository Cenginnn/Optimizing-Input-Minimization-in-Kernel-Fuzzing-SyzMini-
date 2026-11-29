#!/usr/bin/env python3
"""Summarize final counters from at least three run metrics CSV files.

Inputs must refer to distinct files from independent, equivalently configured runs.
Path checks cannot establish experimental independence; keep run metadata and logs.
"""

import argparse
import csv
import statistics
from datetime import datetime
from pathlib import Path

METRICS = ("executed", "cover", "signal_current", "signal_total", "crashes", "repro")


def final_row(path: Path) -> dict[str, int]:
    with path.open(newline="", encoding="utf-8") as stream:
        reader = csv.DictReader(stream)
        missing = set(METRICS) - set(reader.fieldnames or [])
        if missing:
            raise ValueError(f"{path}: missing columns: {', '.join(sorted(missing))}")
        last = None
        for line_number, row in enumerate(reader, start=2):
            last = {}
            for metric in METRICS:
                raw = row.get(metric)
                if raw is None or not raw.strip().isascii() or not raw.strip().isdecimal():
                    raise ValueError(
                        f"{path}:{line_number}: {metric} must be a non-negative integer; got {raw!r}"
                    )
                last[metric] = int(raw)
    if last is None:
        raise ValueError(f"No data rows in {path}")
    return last

def elapsed_hours(path: Path) -> float | None:
    """Calculate the observed time window from the first and last CSV samples."""
    with path.open(newline="", encoding="utf-8") as stream:
        reader = csv.DictReader(stream)

        first_time = None
        last_time = None

        for row in reader:
            raw_time = row.get("timestamp")

            if not raw_time:
                continue

            try:
                current_time = datetime.strptime(
                    raw_time.strip(),
                    "%Y/%m/%d %H:%M:%S",
                )
            except ValueError as error:
                raise ValueError(
                    f"{path}: invalid timestamp {raw_time!r}"
                ) from error

            if first_time is None:
                first_time = current_time

            last_time = current_time

    if first_time is None or last_time is None:
        return None

    seconds = (last_time - first_time).total_seconds()

    if seconds <= 0:
        return None

    return seconds / 3600

def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("csv", nargs="+", type=Path, help="metrics.csv from separate runs")
    args = parser.parse_args()
    if len(args.csv) < 3:
        parser.error("at least three independent runs are required by the course replication criteria")
    try:
        paths = []
        for path in args.csv:
            if any(path.samefile(previous) for previous in paths):
                raise ValueError(f"Duplicate run input: {path}; provide separate independent runs")
            # Validate even the first input before accepting it.
            if not path.is_file():
                raise ValueError(f"Run CSV is not a file: {path}")
            paths.append(path)
        results = [final_row(path) for path in paths]
    except (OSError, ValueError, csv.Error) as error:
        parser.error(str(error))
    print(f"Runs: {len(results)}")
    print("Metric             mean             sample_stddev")
    for metric in METRICS:
        values = [row[metric] for row in results]
        print(f"{metric:16s} {statistics.mean(values):14.2f} {statistics.stdev(values):18.2f}")
        print("\nPer-run execution throughput")
        print("Run                Hours       Executed/hour")
        
        for path, row in zip(paths, results):
            hours = elapsed_hours(path)
        
            if hours is None:
                print(f"{path.parent.name:18s} {'N/A':>8s} {'N/A':>18s}")
                continue
        
            throughput = row["executed"] / hours
        
            print(
                f"{path.parent.name:18s} "
                f"{hours:8.2f} "
                f"{throughput:18,.0f}"
            )
    print("\nNote: compare runs only when duration, VM count, CPU/memory, kernel, workload and other settings are equivalent.")


if __name__ == "__main__":
    main()

