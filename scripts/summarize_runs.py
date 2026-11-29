#!/usr/bin/env python3
"""Summarize final counters from at least three run metrics CSV files.

Inputs must refer to distinct files from independent, equivalently configured runs.
Path checks cannot establish experimental independence; keep run metadata and logs.
"""

import argparse
import csv
import statistics
import os
import tempfile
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

def observed_window(path: Path) -> tuple[float | None, float | None]:
    """Return sampled hours and executed/hour using the counter delta.

    This is the first-to-last status sample window, not the full process runtime.
    Older CSVs without timestamps remain valid for final-counter summaries.
    """
    with path.open(newline="", encoding="utf-8") as stream:
        reader = csv.DictReader(stream)
        if "timestamp" not in (reader.fieldnames or []):
            return None, None
        first_time = previous_time = None
        first_count = previous_count = None
        for line, row in enumerate(reader, start=2):
            try:
                current = datetime.strptime(row.get("timestamp") or "", "%Y/%m/%d %H:%M:%S")
                count = int(row["executed"])
            except (ValueError, TypeError, KeyError) as error:
                raise ValueError(f"{path}:{line}: invalid timestamp or executed counter") from error
            if previous_time is not None and current < previous_time:
                raise ValueError(f"{path}:{line}: timestamps move backwards; split restarted sessions")
            if previous_count is not None and count < previous_count:
                raise ValueError(f"{path}:{line}: executed counter decreased; split restarted sessions")
            if first_time is None:
                first_time, first_count = current, count
            previous_time, previous_count = current, count
    if first_time is None:
        return None, None
    hours = (previous_time - first_time).total_seconds() / 3600
    if hours <= 0:
        return None, None
    return hours, (previous_count - first_count) / hours


def elapsed_hours(path: Path) -> float | None:
    """Compatibility helper for callers of the earlier script."""
    return observed_window(path)[0]


def export_summary(output: Path, paths: list[Path], results: list[dict[str, int]]) -> None:
    """Atomically export statistics, preserving input files and prior output on error."""
    if any(output.resolve() == path.resolve() or
           (output.exists() and output.samefile(path)) for path in paths):
        raise ValueError("summary output must not overwrite an input CSV")
    temporary = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="w", newline="", encoding="utf-8", dir=output.parent,
            prefix=f".{output.name}.", suffix=".tmp", delete=False,
        ) as stream:
            temporary = Path(stream.name)
            writer = csv.writer(stream)
            writer.writerow(["metric", "runs", "mean", "sample_stddev", "min", "max"])
            for metric in METRICS:
                values = [row[metric] for row in results]
                writer.writerow([metric, len(values), statistics.mean(values),
                                 statistics.stdev(values), min(values), max(values)])
        os.replace(temporary, output)
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("csv", nargs="+", type=Path, help="metrics.csv from separate runs")
    parser.add_argument("-o", "--output", type=Path, help="optional final-counter summary CSV; parent directory must exist")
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
        windows = [observed_window(path) for path in paths]
        if args.output is not None:
            export_summary(args.output, paths, results)
    except (OSError, ValueError, csv.Error) as error:
        parser.error(str(error))
    print(f"Runs: {len(results)}")
    print("Metric             mean             sample_stddev")
    for metric in METRICS:
        values = [row[metric] for row in results]
        print(f"{metric:16s} {statistics.mean(values):14.2f} {statistics.stdev(values):18.2f}")
    print("\nPer-run execution throughput (observed sample window)")
    print("Run                Hours       Executed/hour")
    for path, (hours, throughput) in zip(paths, windows):
        if hours is None:
            print(f"{path.parent.name:18s} {'N/A':>8s} {'N/A':>18s}")
        else:
            print(f"{path.parent.name:18s} {hours:8.2f} {throughput:18,.0f}")
    print("\nNote: compare runs only when duration, VM count, CPU/memory, kernel, workload and other settings are equivalent.")


if __name__ == "__main__":
    main()

