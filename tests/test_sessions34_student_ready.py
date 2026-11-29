import csv
import json
import runpy
import shutil
import subprocess
import sys
import tempfile
import types
import unittest
from pathlib import Path
from unittest import mock

from session04_scheduler.code import interference


ROOT = Path(__file__).resolve().parents[1]


def fake_client(*, flush_result=True):
    client = types.ModuleType("client")
    client.DEFAULT_URL = "http://unused"
    client.flush_cache = lambda *args, **kwargs: flush_result
    client.random_ids = lambda n, seed=None: [1] * n
    client.generate = lambda *args, **kwargs: {
        "prompt_tokens": 1,
        "cached_tokens": 0,
        "ttft": 0.01,
    }
    return client


class CacheFlushTests(unittest.TestCase):
    def test_prefix_basics_aborts_when_cache_flush_fails(self):
        requests = types.ModuleType("requests")
        response = mock.Mock()
        response.json.return_value = {"output_ids": [2] * 16}
        requests.post = mock.Mock(return_value=response)
        with mock.patch.dict(sys.modules, {"client": fake_client(flush_result=False), "requests": requests}):
            with self.assertRaises(SystemExit) as caught:
                runpy.run_path(str(ROOT / "session03_kvcache_radix/code/prefix_basics.py"), run_name="__main__")
        self.assertNotEqual(caught.exception.code, 0)
        requests.post.assert_not_called()

    def test_prefix_sweep_aborts_when_cache_flush_fails(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "prefix.csv"
            argv = ["prefix_sweep.py", "--prefix-lens", "0", "--repeat", "1", "--out", str(out)]
            with mock.patch.dict(sys.modules, {"client": fake_client(flush_result=False)}):
                with mock.patch.object(sys, "argv", argv):
                    with self.assertRaises(SystemExit) as caught:
                        runpy.run_path(str(ROOT / "session03_kvcache_radix/code/prefix_sweep.py"), run_name="__main__")
            self.assertNotEqual(caught.exception.code, 0)
            self.assertFalse(out.exists())


class InterferenceMetadataTests(unittest.TestCase):
    def test_csv_and_timeline_preserve_join_and_repeat_metadata(self):
        def generate(*, input_ids, **kwargs):
            now = interference.time.perf_counter()
            if len(input_ids) == 4:
                return {
                    "itls": [0.01, 0.2],
                    "e2e": 1.0,
                    "token_times": [now - 0.1, now + 5.0],
                }
            return {"t_start": now, "ttft": 0.02}

        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "interference.csv"
            timeline = Path(tmp) / "timeline.json"
            argv = [
                "interference.py", "--victims", "2", "--victim-in", "4", "--victim-out", "8",
                "--aggressor-in", "16", "--aggressor-at", "0", "--run-id", "repeat-7",
                "--tag", "chunk-test", "--out", str(out), "--timeline", str(timeline),
            ]
            with mock.patch.object(interference, "flush_cache", return_value=True), \
                    mock.patch.object(interference, "generate", side_effect=generate), \
                    mock.patch.object(sys, "argv", argv):
                try:
                    interference.main()
                except SystemExit as error:
                    self.fail(f"interference rejected --run-id: {error}")
            with out.open(newline="") as stream:
                row = next(csv.DictReader(stream))
            data = json.loads(timeline.read_text())

        expected = {
            "aggressor_in": "16",
            "victim_in": "4",
            "victim_out": "8",
            "aggressor_at": "0",
            "run_id": "repeat-7",
        }
        self.assertEqual({key: row.get(key) for key in expected}, expected)
        self.assertEqual({key: str(data.get(key)) for key in expected}, expected)
        self.assertAlmostEqual(float(row["victim_itl_ms_max"]), 200.0)
        # The SSE chunk arrived after 5.1s, even though its per-token-normalized ITL is 200ms.
        self.assertAlmostEqual(float(row["victim_worst_gap_ms_max"]), 5100.0)


class InterferenceAnalysisTests(unittest.TestCase):
    def test_joined_analysis_applies_worst_gap_slo_before_ttft_selection(self):
        script = ROOT / "session04_scheduler/code/analyze_interference.py"
        self.assertTrue(script.is_file(), "joined interference analysis command is missing")
        fields = [
            "tag", "run_id", "aggressor_in", "victim_in", "victim_out", "aggressor_at",
            "victim_itl_ms_p50", "victim_itl_ms_p99", "victim_itl_ms_max",
            "victim_worst_gap_ms_mean", "victim_worst_gap_ms_max",
            "victim_e2e_s_mean", "aggressor_ttft_ms_mean",
        ]
        rows = [
            ("chunk1024", 8000, 3.6533, 61.7864, 61.9943, 68.6769),
            ("chunk1024mx", 8000, 6.0626, 10.5420, 10.6385, 73.6941),
            ("chunk1024", 16000, 4.1230, 148.7852, 148.9170, 158.6306),
            ("chunk1024mx", 16000, 9.7367, 13.6637, 13.9479, 163.7724),
        ]
        with tempfile.TemporaryDirectory() as tmp:
            paths = []
            for length in (8000, 16000):
                path = Path(tmp) / f"s04_{length}.csv"
                with path.open("w", newline="") as stream:
                    writer = csv.DictWriter(stream, fieldnames=fields)
                    writer.writeheader()
                    for tag, aggressor_in, p99, worst_mean, worst_max, ttft in rows:
                        if aggressor_in != length:
                            continue
                        writer.writerow({
                            "tag": tag, "run_id": "h100-main", "aggressor_in": aggressor_in,
                            "victim_in": 256, "victim_out": 768, "aggressor_at": "0.5",
                            "victim_itl_ms_p50": 2.8, "victim_itl_ms_p99": p99,
                            "victim_itl_ms_max": worst_max,
                            "victim_worst_gap_ms_mean": worst_mean,
                            "victim_worst_gap_ms_max": worst_max,
                            "victim_e2e_s_mean": 2.3, "aggressor_ttft_ms_mean": ttft,
                        })
                paths.append(path)
            out = Path(tmp) / "joined.csv"
            plot = Path(tmp) / "nested" / "slo.png"
            argv = [str(script), *(str(path) for path in paths), "--slo-worst-gap-ms", "100",
                    "--out", str(out), "--plot", str(plot)]
            with mock.patch.object(sys, "argv", argv):
                runpy.run_path(str(script), run_name="__main__")
            with out.open(newline="") as stream:
                analyzed = list(csv.DictReader(stream))
            self.assertTrue(plot.is_file())

        self.assertEqual(len(analyzed), 4)
        by_key = {(row["aggressor_in"], row["tag"]): row for row in analyzed}
        self.assertEqual(by_key[("16000", "chunk1024")]["slo_pass"], "no")
        self.assertEqual(by_key[("16000", "chunk1024mx")]["selected"], "yes")
        self.assertEqual(by_key[("8000", "chunk1024")]["selected"], "yes")
        self.assertEqual(by_key[("16000", "chunk1024")]["selected"], "")
        self.assertIn("victim_itl_ms_p99", analyzed[0])


class PlotTimelineTests(unittest.TestCase):
    def test_creates_missing_output_parent(self):
        with tempfile.TemporaryDirectory() as tmp:
            timeline = Path(tmp) / "timeline.json"
            timeline.write_text(json.dumps({
                "tag": "chunk1024", "aggressors": {"0": {"arrive_s": 0.5}},
                "victims": {"0": [0.1, 0.2, 0.8]},
            }))
            out = Path(tmp) / "new" / "nested" / "timeline.png"
            result = subprocess.run(
                [sys.executable, str(ROOT / "session04_scheduler/code/plot_timeline.py"),
                 str(timeline), "--out", str(out)],
                text=True, capture_output=True,
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertTrue(out.is_file())


class RetractionSweepTests(unittest.TestCase):
    def test_stops_server_when_measurement_fails(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            code_dir = root / "session04_scheduler/code"
            common_dir = root / "common"
            code_dir.mkdir(parents=True)
            common_dir.mkdir()
            script = code_dir / "retraction_sweep.sh"
            shutil.copy2(ROOT / "session04_scheduler/code/retraction_sweep.sh", script)
            (root / "results").mkdir()
            (root / "logs").mkdir()
            (common_dir / "env.sh").write_text(
                f'RESULT_DIR="{root}/results"\nLOG_DIR="{root}/logs"\nexport STOP_FILE="{root}/stopped.txt"\n'
            )
            (common_dir / "launch.sh").write_text('#!/usr/bin/env bash\nexit 0\n')
            (common_dir / "stop.sh").write_text('#!/usr/bin/env bash\necho stopped >> "$STOP_FILE"\n')
            (code_dir / "retraction_demo.py").write_text('raise SystemExit(23)\n')
            result = subprocess.run(["bash", str(script), "30000"], cwd=root, text=True, capture_output=True)
            stopped = (root / "stopped.txt").read_text() if (root / "stopped.txt").exists() else ""

        self.assertNotEqual(result.returncode, 0)
        self.assertIn("stopped", stopped)

    def test_failed_launch_does_not_stop_preexisting_server(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            code_dir = root / "session04_scheduler/code"
            common_dir = root / "common"
            code_dir.mkdir(parents=True)
            common_dir.mkdir()
            script = code_dir / "retraction_sweep.sh"
            shutil.copy2(ROOT / "session04_scheduler/code/retraction_sweep.sh", script)
            (root / "results").mkdir()
            (root / "logs").mkdir()
            (common_dir / "env.sh").write_text(
                f'RESULT_DIR="{root}/results"\nLOG_DIR="{root}/logs"\nexport STOP_FILE="{root}/stopped.txt"\n'
            )
            (common_dir / "launch.sh").write_text('#!/usr/bin/env bash\nexit 17\n')
            (common_dir / "stop.sh").write_text('#!/usr/bin/env bash\necho stopped >> "$STOP_FILE"\n')
            result = subprocess.run(["bash", str(script), "30000"], cwd=root, text=True, capture_output=True)
            stopped = (root / "stopped.txt").read_text() if (root / "stopped.txt").exists() else ""

        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(stopped, "")


if __name__ == "__main__":
    unittest.main()
