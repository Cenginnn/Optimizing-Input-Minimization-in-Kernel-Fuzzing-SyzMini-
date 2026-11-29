"""Synthetic regression checks; no kernel experiments are performed."""
import csv
import importlib.util
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "summarize_runs.py"
spec = importlib.util.spec_from_file_location("summary", SCRIPT)
summary = importlib.util.module_from_spec(spec)
spec.loader.exec_module(summary)


class SummaryTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.paths = []
        for i in range(3):
            path = self.root / f"run{i}.csv"
            self.write_run(path, [100, 120 + i * 10])
            self.paths.append(path)

    def write_run(self, path, counts, times=None):
        if times is None:
            times = ["2026/11/29 12:00:00", "2026/11/29 13:00:00"]
        with path.open("w", newline="") as stream:
            writer = csv.DictWriter(stream, fieldnames=["timestamp", *summary.METRICS])
            writer.writeheader()
            for timestamp, count in zip(times, counts):
                writer.writerow({"timestamp": timestamp, **dict.fromkeys(summary.METRICS, count)})

    def cli(self, *extra):
        return subprocess.run([sys.executable, str(SCRIPT), *map(str, self.paths), *map(str, extra)],
                              capture_output=True, text=True)

    def test_counter_delta_instead_of_total(self):
        self.assertEqual(summary.observed_window(self.paths[0]), (1.0, 20.0))

    def test_statistics_and_single_throughput_section(self):
        result = self.cli()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout.count("Per-run execution throughput"), 1)
        self.assertEqual(result.stdout.splitlines()[2].split(), ["executed", "130.00", "10.00"])

    def test_machine_readable_export(self):
        output = self.root / "summary.csv"
        result = self.cli("-o", output)
        self.assertEqual(result.returncode, 0, result.stderr)
        with output.open() as stream:
            rows = list(csv.DictReader(stream))
        self.assertEqual(len(rows), 6)
        self.assertEqual(rows[0], dict(metric="executed", runs="3", mean="130",
                                      sample_stddev="10.0", min="120", max="140"))

    def test_input_overwrite_rejected(self):
        before = self.paths[0].read_bytes()
        self.assertEqual(self.cli("-o", self.paths[0]).returncode, 2)
        self.assertEqual(self.paths[0].read_bytes(), before)

    def test_no_timestamp_legacy_csv(self):
        self.paths[0].write_text("executed,cover,signal_current,signal_total,crashes,repro\n1,2,3,4,5,6\n")
        self.assertEqual(summary.observed_window(self.paths[0]), (None, None))
        self.assertEqual(self.cli().returncode, 0)

    def test_single_sample_and_zero_window(self):
        for counts, times in [([10], ["2026/11/29 12:00:00"]),
                              ([10, 20], ["2026/11/29 12:00:00"] * 2)]:
            self.write_run(self.paths[0], counts, times)
            self.assertEqual(summary.observed_window(self.paths[0]), (None, None))

    def test_backward_timestamp(self):
        self.write_run(self.paths[0], [10, 20], ["2026/11/29 13:00:00", "2026/11/29 12:00:00"])
        self.assertIn("timestamps move backwards", self.cli().stderr)

    def test_counter_reset(self):
        self.write_run(self.paths[0], [100, 10])
        result = self.cli()
        self.assertEqual(result.returncode, 2)
        self.assertIn("counter decreased", result.stderr)

    def test_invalid_timestamp_preserves_output(self):
        self.write_run(self.paths[0], [10, 20], ["invalid", "2026/11/29 13:00:00"])
        output = self.root / "summary.csv"
        output.write_text("previous results")
        self.assertEqual(self.cli("-o", output).returncode, 2)
        self.assertEqual(output.read_text(), "previous results")

    def test_duplicate_run_rejected(self):
        self.paths = [self.paths[0]] * 3
        self.assertEqual(self.cli().returncode, 2)

    def test_invalid_counter(self):
        self.paths[0].write_text("executed,cover,signal_current,signal_total,crashes,repro\n-1,2,3,4,5,6\n")
        self.assertEqual(self.cli().returncode, 2)

    def test_missing_output_directory(self):
        self.assertEqual(self.cli("-o", self.root / "missing" / "summary.csv").returncode, 2)


if __name__ == "__main__":
    unittest.main()
