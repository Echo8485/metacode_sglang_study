"""CPU contract checks for capstone allocation and lossless evaluation."""

import csv
import hashlib
import importlib
import json
import os
import shlex
import subprocess
import sys
import tempfile
import unittest
from collections import Counter
from types import SimpleNamespace
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "final_projects"))


def output_record(text: str) -> dict:
    return {"idx": 0, "text": text, "output_sha256": hashlib.sha256(text.encode("utf-8")).hexdigest()}


def write_campaign(path: Path, baseline_text: str, candidate_text: str) -> None:
    manifest = {"schema": 1, "track": "prefix", "mode": "mock",
                "config_names": ["baseline", "mine"], "profiles": ["standard"], "seeds": [11]}
    (path / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
    with (path / "runs.csv").open("w", newline="", encoding="utf-8") as stream:
        writer = csv.writer(stream)
        writer.writerow(["config", "profile", "seed", "workload_sha256", "expected_requests",
                         "completed", "ttft_ms_p95"])
        for config in manifest["config_names"]:
            writer.writerow([config, "standard", 11, "a" * 64, 1, 1, 10])
    raw = path / "raw"
    raw.mkdir(exist_ok=True)
    for config, text in (("baseline", baseline_text), ("mine", candidate_text)):
        (raw / f"{config}_standard_s11.json").write_text(
            json.dumps({"requests": [output_record(text)]}), encoding="utf-8")


class CapstoneContractTests(unittest.TestCase):
    def test_random_allocation_is_balanced_reproducible_and_has_no_preferences(self):
        try:
            module = importlib.import_module("allocate")
        except ImportError:
            self.fail("balanced random allocation utility is missing")

        students = [f"student-{index}" for index in range(8)]
        first = module.allocate_tracks(students, seed=2027)
        second = module.allocate_tracks(students, seed=2027)
        different_seed = module.allocate_tracks(students, seed=99)

        self.assertEqual(first, second)
        self.assertEqual(set(first), set(students))
        self.assertEqual(sorted(Counter(first.values()).values()), [2, 3, 3])
        self.assertNotEqual(first, different_seed)
        with self.assertRaisesRegex(ValueError, "중복"):
            module.allocate_tracks(["same", "same"], seed=1)

    def test_measure_request_preserves_exact_text_and_output_hash(self):
        from workloads import measure_request

        text = "exact output\nwith whitespace  "
        response = {
            "t_start": 10.0, "e2e": 0.2, "ttft": 0.1, "completion_tokens": 2,
            "prompt_tokens": 1, "token_times": [10.1, 10.2], "text": text,
            "stream_done": True,
        }
        spec = {"idx": 7, "input_ids": [1000], "max_new_tokens": 2}
        with patch("workloads.generate", return_value=response):
            result = measure_request(spec, 10.0, "http://localhost", 1.0)

        self.assertEqual(result.get("text"), text)
        self.assertEqual(result.get("output_sha256"), hashlib.sha256(text.encode("utf-8")).hexdigest())

    def test_campaign_reports_output_mismatch_without_aborting_performance_analysis(self):
        from analyze import load_campaign, summarize_campaign

        root = Path(__file__).resolve().parents[1]
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp)
            write_campaign(path, "same text", "same text")
            manifest, rows = load_campaign(path)
            self.assertEqual(rows[("standard", "mine", 11)]["output_mismatch_count"], 0)
            self.assertEqual(rows[("standard", "mine", 11)]["output_comparisons"], 1)

            write_campaign(path, "same text", "different text")
            manifest, rows = load_campaign(path)
            candidate = rows[("standard", "mine", 11)]
            self.assertEqual(candidate["output_mismatch_count"], 1)
            self.assertEqual(candidate["output_comparisons"], 1)
            self.assertEqual(candidate["output_match_percent"], 0.0)
            summary = summarize_campaign(manifest, rows, 100, 100, 12)
            mine = next(row for row in summary if row["config"] == "mine")
            self.assertEqual(mine["output_mismatch_count"], 1)
            self.assertEqual(mine["output_comparisons"], 1)
            self.assertEqual(mine["output_match_percent"], 0.0)

            summary_path = path / "summary.csv"
            result = subprocess.run(
                [sys.executable, str(root / "final_projects/analyze.py"), str(path),
                 "--csv", str(summary_path)],
                cwd=root, capture_output=True, text=True, check=False,
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn("output_mismatch_count=1/1", result.stdout)
            self.assertIn("output_match_percent=0.000", result.stdout)
            with summary_path.open(newline="", encoding="utf-8") as stream:
                written = {row["config"]: row for row in csv.DictReader(stream)}
            self.assertEqual(float(written["mine"]["output_mismatch_count"]), 1)
            self.assertEqual(float(written["mine"]["output_comparisons"]), 1)

    def test_runner_writes_per_run_output_divergence_metrics(self):
        runner = importlib.import_module("run")
        with tempfile.TemporaryDirectory() as temp:
            output = Path(temp) / "campaign"
            args = SimpleNamespace(
                out=output, mock_url="http://mock", track="prefix", profiles=["standard"],
                seeds=[11], configs=["baseline", "mine"], order="grouped", timeout=1.0,
            )
            manifest = {"schema": 1, "track": "prefix", "mode": "mock", "profiles": ["standard"],
                        "seeds": [11], "config_names": ["baseline", "mine"]}

            def measurement(text):
                return {"expected_requests": 1, "workload_sha256": "a" * 64, "errors": [],
                        "metrics": {"completed": 1, "ttft_ms_p95": 10.0},
                        "requests": [output_record(text)]}

            with patch("run.metadata", return_value=manifest), \
                    patch("run.server_info", return_value={"mock": True}), \
                    patch("run.make_workload", return_value=([{"idx": 0}], 1)), \
                    patch("run.warm_up"), \
                    patch("run.execute_workload", side_effect=[measurement("base"), measurement("different")]):
                runner.execute(args, {"baseline": [], "mine": []})

            with (output / "runs.csv").open(newline="", encoding="utf-8") as stream:
                rows = {row["config"]: row for row in csv.DictReader(stream)}
            self.assertEqual(rows["baseline"]["output_mismatch_count"], "0")
            self.assertEqual(rows["baseline"]["output_comparisons"], "1")
            self.assertEqual(rows["mine"]["output_mismatch_count"], "1")
            self.assertEqual(rows["mine"]["output_comparisons"], "1")
            self.assertEqual(float(rows["mine"]["output_match_percent"]), 0.0)

    def test_cuda_graph_flags_match_v0523_and_allow_decode_batch_lists(self):
        runner = importlib.import_module("run")
        runner.validate_server_args("mine", ["--cuda-graph-bs-decode", "1", "2", "4"])
        for stale in ("--cuda-graph-bs", "--cuda-graph-max-bs"):
            with self.subTest(stale=stale), self.assertRaisesRegex(ValueError, "검토되지 않은"):
                runner.validate_server_args("mine", [stale, "1"])
        with self.assertRaisesRegex(ValueError, "값이 필요"):
            runner.validate_server_args("mine", ["--cuda-graph-bs-decode", "--disable-cuda-graph"])

    def test_quality_changing_and_unreviewed_flags_are_rejected_before_execution(self):
        runner = importlib.import_module("run")
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp)
            for index, extra in enumerate((["--quantization", "fp8"], ["--attention-backend", "fa3"])):
                with self.subTest(extra=extra):
                    config = path / f"config-{index}.json"
                    config.write_text(json.dumps({"prefix": {
                        "common": [], "configs": {"baseline": [], "bad": extra},
                    }}), encoding="utf-8")
                    output = path / f"output-{index}"
                    argv = ["run.py", "prefix", "--configs", "baseline,bad", "--out", str(output),
                            "--config-file", str(config)]
                    with patch("run.execute") as execute, patch.object(sys, "argv", argv):
                        with self.assertRaises(SystemExit) as stopped:
                            runner.main()
                    self.assertEqual(stopped.exception.code, 2)
                    execute.assert_not_called()
                    self.assertFalse(output.exists())

    def test_submission_script_runs_custom_candidate_and_preregistered_analysis(self):
        root = Path(__file__).resolve().parents[1]
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp)
            fake_bin = path / "bin"
            fake_bin.mkdir()
            calls = path / "calls.txt"
            fake_python = fake_bin / "python3"
            fake_python.write_text('#!/bin/sh\nprintf "%s\\n" "$*" >> "$CAPSTONE_CALLS"\n', encoding="utf-8")
            fake_python.chmod(0o755)
            output = path / "confirm"
            config = path / "my_configs.json"
            config.write_text("{}", encoding="utf-8")
            env = {**os.environ, "PATH": f"{fake_bin}:{os.environ['PATH']}", "CAPSTONE_CALLS": str(calls)}
            subprocess.run(
                ["bash", str(root / "final_projects/submission_run.sh"), str(output), str(config)],
                cwd=root, env=env, check=True, capture_output=True, text=True,
            )
            invocations = [shlex.split(line) for line in calls.read_text(encoding="utf-8").splitlines()]

        self.assertEqual(len(invocations), 2)
        run, analysis = invocations
        self.assertEqual(run[0], "final_projects/run.py")
        self.assertEqual(run[run.index("--configs") + 1], "baseline,mine")
        self.assertEqual(run[run.index("--config-file") + 1], str(config))
        self.assertEqual(analysis[0], "final_projects/analyze.py")
        self.assertEqual(analysis[1], str(output))
        expected_options = {
            "--chat-itl-ms": "100", "--chat-gap-ms": "100", "--deadline-s": "12",
            "--csv": str(output / "summary.csv"), "--plot": str(output / "summary.png"),
        }
        for flag, value in expected_options.items():
            self.assertEqual(analysis[analysis.index(flag) + 1], value)


if __name__ == "__main__":
    unittest.main()
