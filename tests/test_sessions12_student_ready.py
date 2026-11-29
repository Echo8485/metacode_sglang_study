import csv
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from common import loadgen


ROOT = Path(__file__).resolve().parents[1]


class LoadgenSummaryTests(unittest.TestCase):
    def test_summary_includes_configured_sharing_ratio(self):
        cases = [(128, 384, 0.25), (0, 0, 0.0)]
        for shared, suffix, expected in cases:
            with self.subTest(shared=shared, suffix=suffix), patch.object(
                sys, "argv", [
                    "loadgen.py", "--warmup", "0", "--concurrency", "1",
                    "--shared-prefix-len", str(shared), "--input-len", str(suffix),
                ]
            ), patch.object(loadgen, "make_random_requests", return_value=[]), patch.object(
                loadgen, "run_requests", return_value=([], 0.0)
            ), patch.object(loadgen, "summarize", return_value={"num_errors": 0}), patch.object(
                loadgen, "print_row"
            ) as print_row:
                loadgen.main()
                row = print_row.call_args.args[0]
                self.assertEqual(row["sharing_ratio"], expected)


class Session01SchemaTests(unittest.TestCase):
    def test_whole_batch_wall_time_is_named_batch_makespan(self):
        paths = [
            ROOT / "session01_fundamentals/code/hf_generate_baseline.py",
            ROOT / "session01_fundamentals/code/sglang_same_workload.py",
        ]
        for path in paths:
            with self.subTest(path=path.name):
                source = path.read_text()
                self.assertIn('"batch_makespan_s"', source)
                self.assertNotIn('"e2e_s"', source)

        for name in ("s01_hf.csv", "s01_sglang.csv"):
            with self.subTest(path=name):
                with (ROOT / "docs/worked-results/data" / name).open(newline="") as stream:
                    fields = next(csv.reader(stream))
                self.assertIn("batch_makespan_s", fields)
                self.assertNotIn("e2e_s", fields)


class Session01PlotPreparationTests(unittest.TestCase):
    def test_prepares_fair_engine_and_input_plot_schemas(self):
        data = ROOT / "docs/worked-results/data"
        with tempfile.TemporaryDirectory() as tmp:
            result = subprocess.run([
                sys.executable, ROOT / "session01_fundamentals/code/prepare_plots.py",
                "--manual", data / "s01_manual.csv",
                "--hf-generate", data / "s01_hf.csv",
                "--sglang", data / "s01_sglang.csv",
                "--ttft", data / "s01_ttft_vs_inlen.csv",
                "--out-dir", tmp,
            ], capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stderr)
            with (Path(tmp) / "s01_plot_batch.csv").open(newline="") as stream:
                batch = list(csv.DictReader(stream))
            with (Path(tmp) / "s01_plot_input.csv").open(newline="") as stream:
                input_rows = list(csv.DictReader(stream))
            self.assertNotIn(b"\r\n", (Path(tmp) / "s01_plot_batch.csv").read_bytes())
            self.assertNotIn(b"\r\n", (Path(tmp) / "s01_plot_input.csv").read_bytes())

        self.assertEqual(len(batch), 6)
        self.assertEqual(batch[0]["tokens_per_s"], "67.3")
        self.assertEqual(batch[0]["batch_makespan_s"], "0.951")
        self.assertEqual(batch[-1]["tokens_per_s"], "6620.5")
        self.assertFalse(any("decode forward" in row["scope"] for row in batch))
        self.assertEqual(len(input_rows), 6)
        self.assertEqual(input_rows[0]["ms"], "18.57")
        self.assertEqual(input_rows[-1]["ms"], "14.5707")

    def test_engine_plot_rejects_mismatched_workloads(self):
        data = ROOT / "docs/worked-results/data"
        with tempfile.TemporaryDirectory() as tmp:
            mismatched = Path(tmp) / "hf.csv"
            with (data / "s01_hf.csv").open(newline="") as stream:
                rows = list(csv.DictReader(stream))
                fields = list(rows[0])
            rows[0]["out_len"] = "128"
            with mismatched.open("w", newline="") as stream:
                writer = csv.DictWriter(stream, fieldnames=fields)
                writer.writeheader()
                writer.writerows(rows)
            result = subprocess.run([
                sys.executable, ROOT / "session01_fundamentals/code/prepare_plots.py",
                "--manual", data / "s01_manual.csv", "--hf-generate", mismatched,
                "--sglang", data / "s01_sglang.csv", "--ttft", data / "s01_ttft_vs_inlen.csv",
                "--out-dir", Path(tmp) / "out",
            ], capture_output=True, text=True)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("batch/in_len/out_len", result.stderr)


class Session02WorkloadTests(unittest.TestCase):
    def test_concurrency_sweep_keeps_workload_seed_fixed(self):
        source = (ROOT / "session02_architecture_batching/code/sweep_concurrency.sh").read_text()
        self.assertIn("--flush-cache --warmup-requests 2 --seed 7", source)
        self.assertNotIn('--seed "${C}"', source)

    def test_benchmark_csv_uses_unix_line_endings(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "sweep.csv"
            result = subprocess.run([
                sys.executable, ROOT / "session02_architecture_batching/code/bench_to_csv.py",
                ROOT / "docs/worked-results/data/s02_base_review.jsonl", "--out", out,
            ], capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertNotIn(b"\r\n", out.read_bytes())

    def test_capacity_tool_requires_a_higher_failure_when_top_grid_passes(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "sweep.csv"
            with path.open("w", newline="") as stream:
                writer = csv.writer(stream)
                writer.writerows([
                    ["max_concurrency", "output_throughput", "p95_ttft_ms", "p95_itl_ms"],
                    [1, 400, 10, 2], [128, 16000, 400, 7],
                ])
            result = subprocess.run([
                sys.executable, ROOT / "session02_architecture_batching/code/find_capacity.py",
                path, "--slo", "p95_ttft_ms=500", "--slo", "p95_itl_ms=50",
            ], capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("최고 측정 통과 grid point", result.stdout)
        self.assertIn("더 높은 부하", result.stdout)
        self.assertIn("한계/용량으로 부를 수 없습니다", result.stdout)


if __name__ == "__main__":
    unittest.main()
