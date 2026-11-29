"""CPU regression tests for Session 5–6 measurement-safe student tools."""

import csv
import io
import json
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch

from common import client
from session05_execution.code import onebatch_to_csv, spec_ngram
from session06_benchmark_production.code import metrics_probe, repeat_stats


class _StreamResponse:
    def __init__(self, chunks):
        self._lines = [
            ("data: " + json.dumps(chunk)).encode() for chunk in chunks
        ] + [b"data: [DONE]"]

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return None

    def raise_for_status(self):
        return None

    def iter_lines(self):
        return iter(self._lines)


class ClientTests(unittest.TestCase):
    def test_generate_exposes_tokens_in_first_stream_chunk(self):
        chunks = [
            {"text": "abcd", "meta_info": {"completion_tokens": 4}},
            {"text": "abcdef", "meta_info": {"completion_tokens": 6}},
        ]
        with patch("common.client.requests.post", return_value=_StreamResponse(chunks)):
            result = client.generate(prompt="work", max_new_tokens=6)
        self.assertEqual(result["first_chunk_tokens"], 4)
        self.assertEqual(result["completion_tokens"], 6)


class OneBatchTests(unittest.TestCase):
    def test_per_run_weight_and_kv_byte_overrides_are_recorded(self):
        records = [{
            "run_name": name,
            "batch_size": 1,
            "input_len": 512,
            "output_len": 64,
            "prefill_latency": 0.01,
            "prefill_throughput": 51200,
            "median_decode_latency": 0.002,
            "median_decode_throughput": 500,
        } for name in ("bf16", "fp8w", "fp8kv")]
        with tempfile.TemporaryDirectory() as temp:
            source = Path(temp) / "onebatch.jsonl"
            out = Path(temp) / "onebatch.csv"
            source.write_text("".join(json.dumps(row) + "\n" for row in records))
            argv = ["onebatch_to_csv.py", str(source), "--out", str(out),
                    "--weight-gb-by-run", "fp8w=2.031", "--kv-bytes-by-run", "fp8kv=57344"]
            with patch.object(sys, "argv", argv):
                onebatch_to_csv.main()
            with out.open(newline="") as stream:
                rows = {row["run_name"]: row for row in csv.DictReader(stream)}
            self.assertNotIn(b"\r\n", out.read_bytes())
        self.assertEqual(rows["bf16"]["est_step_gb"], "3.502")
        self.assertEqual(rows["fp8w"]["est_step_gb"], "2.093")
        self.assertEqual(rows["fp8kv"]["est_step_gb"], "3.471")
        self.assertEqual(rows["fp8w"]["weight_gb"], "2.031")
        self.assertEqual(rows["fp8kv"]["kv_bytes_per_token"], "57344.0")

    def test_on_off_join_preserves_repeat_and_computes_effect_ratio(self):
        from session05_execution.code import compare_arms

        fieldnames = ["run_name", "repeat", "input_len", "output_len", "batch_size",
                      "median_decode_latency_ms"]
        values = [
            ("base", "r1", 512, 64, 1, 2.5),
            ("nograph", "r1", 512, 64, 1, 10.0),
            ("base", "r2", 512, 64, 1, 3.0),
            ("nograph", "r2", 512, 64, 1, 12.0),
            ("base_2k", "r1", 2048, 64, 1, 4.0),
            ("nograph_2k", "r1", 2048, 64, 1, 8.0),
        ]
        with tempfile.TemporaryDirectory() as temp:
            source = Path(temp) / "onebatch.csv"
            out = Path(temp) / "nested" / "effects.csv"
            with source.open("w", newline="") as stream:
                writer = csv.writer(stream)
                writer.writerow(fieldnames)
                writer.writerows(values)
            argv = ["compare_arms.py", str(source), "--on", "base,base_2k",
                    "--off", "nograph,nograph_2k", "--keys", "input_len,output_len,batch_size",
                    "--repeat", "repeat", "--metric", "median_decode_latency_ms", "--out", str(out)]
            with patch.object(sys, "argv", argv):
                compare_arms.main()
            with out.open(newline="") as stream:
                rows = list(csv.DictReader(stream))
            self.assertNotIn(b"\r\n", out.read_bytes())
        self.assertEqual(len(rows), 3)
        self.assertEqual(rows[0]["repeat"], "r1")
        self.assertEqual(rows[0]["effect_off_over_on"], "4.0000")
        self.assertEqual(rows[2]["input_len"], "2048")


class ProfilerScriptTests(unittest.TestCase):
    def test_warm_load_finishes_before_profiler_starts(self):
        root = Path(__file__).resolve().parents[1]
        script = (root / "session06_benchmark_production/code/profile_decode.sh").read_text()
        self.assertLess(script.index("prof_warm_${TAG}"), script.index("/start_profile"))
        warm_command = script[:script.index("/start_profile")]
        self.assertIn("--output-len 128", warm_command)


class MetricsProbeTests(unittest.TestCase):
    def test_scrape_aggregates_labeled_histogram_series(self):
        payload = "\n".join([
            'sglang:time_to_first_token_seconds_bucket{is_streaming="false",le="0.1"} 1.0',
            'sglang:time_to_first_token_seconds_bucket{is_streaming="true",le="0.1"} 3.0',
            'sglang:time_to_first_token_seconds_bucket{is_streaming="false",le="+Inf"} 1.0',
            'sglang:time_to_first_token_seconds_bucket{is_streaming="true",le="+Inf"} 5.0',
            'sglang:time_to_first_token_seconds_count{is_streaming="false"} 1.0',
            'sglang:time_to_first_token_seconds_count{is_streaming="true"} 5.0',
        ])
        response = type("Response", (), {"text": payload})()
        with patch("session06_benchmark_production.code.metrics_probe.requests.get", return_value=response):
            scraped = metrics_probe.scrape("http://localhost")
        self.assertEqual(dict(scraped["time_to_first_token_seconds_bucket"])[0.1], 4.0)
        self.assertEqual(dict(scraped["time_to_first_token_seconds_bucket"])[float("inf")], 6.0)
        self.assertEqual(scraped["time_to_first_token_seconds_count"], 6.0)

    def test_interval_snapshot_subtracts_histogram_buckets_and_counters(self):
        before = {
            "num_running_reqs": 4,
            "prompt_tokens_total": 100,
            "time_to_first_token_seconds_bucket": [(0.1, 2), (float("inf"), 2)],
            "time_to_first_token_seconds_count": 2,
        }
        after = {
            "num_running_reqs": 7,
            "prompt_tokens_total": 250,
            "time_to_first_token_seconds_bucket": [(0.1, 3), (float("inf"), 5)],
            "time_to_first_token_seconds_count": 5,
        }
        delta = metrics_probe.subtract_metrics(before, after)
        self.assertEqual(delta["prompt_tokens_total"], 150)
        self.assertEqual(delta["time_to_first_token_seconds_count"], 3)
        self.assertEqual(delta["time_to_first_token_seconds_bucket"], [(0.1, 1), (float("inf"), 3)])
        self.assertEqual(delta["num_running_reqs"], 7)
        self.assertEqual(metrics_probe.hist_quantile(delta["time_to_first_token_seconds_bucket"], 0.5), 0.1)

    def test_cli_pre_post_snapshots_show_interval_histogram(self):
        before = {
            "prompt_tokens_total": 10,
            "time_to_first_token_seconds_bucket": [(0.1, 0), (float("inf"), 0)],
            "time_to_first_token_seconds_count": 0,
        }
        after = {
            "prompt_tokens_total": 30,
            "time_to_first_token_seconds_bucket": [(0.1, 1), (float("inf"), 1)],
            "time_to_first_token_seconds_count": 1,
        }
        with tempfile.TemporaryDirectory() as temp:
            before_path = Path(temp) / "before.json"
            after_path = Path(temp) / "after.json"
            stdout = io.StringIO()
            with patch("session06_benchmark_production.code.metrics_probe.scrape", side_effect=[before, after]):
                with patch.object(sys, "argv", ["metrics_probe.py", "--snapshot", str(before_path)]):
                    metrics_probe.main()
                with patch.object(sys, "argv", ["metrics_probe.py", "--before", str(before_path),
                                                "--snapshot", str(after_path)]), redirect_stdout(stdout):
                    metrics_probe.main()
            self.assertTrue(after_path.exists())
        self.assertIn("구간", stdout.getvalue())
        self.assertIn("prompt_tokens_total", stdout.getvalue())
        self.assertIn("20", stdout.getvalue())
        self.assertIn("(n=1)", stdout.getvalue())


class RepeatStatsTests(unittest.TestCase):
    def test_paired_difference_ci_uses_candidate_minus_baseline(self):
        fieldnames = ["tag", "seed", "output_tok_per_s"]
        values = [("A", "s11", 100), ("B", "s11", 102),
                  ("A", "s22", 100), ("B", "s22", 104)]
        with tempfile.TemporaryDirectory() as temp:
            source = Path(temp) / "paired.csv"
            with source.open("w", newline="") as stream:
                writer = csv.writer(stream)
                writer.writerow(fieldnames)
                writer.writerows(values)
            argv = ["repeat_stats.py", str(source), "--group", "tag",
                    "--metrics", "output_tok_per_s", "--baseline", "A", "--candidate", "B",
                    "--pair-by", "seed"]
            stdout = io.StringIO()
            with patch.object(sys, "argv", argv), redirect_stdout(stdout):
                repeat_stats.main()
        output = stdout.getvalue()
        self.assertIn("paired B - A", output)
        self.assertIn("pair-by=seed", output)
        self.assertIn("+2.0,+4.0", output)
        self.assertIn("+3.00", output)
        self.assertIn("[-9.71, +15.71]", output)


class SpecNgramTests(unittest.TestCase):
    def test_run_uses_fixed_work_and_subtracts_actual_first_chunk_tokens(self):
        response = {
            "e2e": 1.1,
            "ttft": 0.1,
            "completion_tokens": 6,
            "first_chunk_tokens": 4,
            "itls": [0.25, 0.25],
            "text": "abcdef",
            "stream_done": True,
        }
        with patch("session05_execution.code.spec_ngram.generate", return_value=response) as generate:
            rows = spec_ngram.run(lambda i: "same prompt", 1, 1, 6, "http://localhost")
        self.assertEqual(rows[0]["n"], 6)
        self.assertEqual(rows[0]["tok_per_s"], 2.0)
        self.assertEqual(generate.call_args.kwargs["ignore_eos"], True)
        self.assertEqual(len(rows[0]["output_sha256"]), 64)

    def test_run_rejects_early_eos_or_incomplete_stream(self):
        response = {
            "e2e": 1.0,
            "ttft": 0.1,
            "completion_tokens": 5,
            "first_chunk_tokens": 1,
            "itls": [0.1],
            "text": "short",
            "stream_done": True,
        }
        with patch("session05_execution.code.spec_ngram.generate", return_value=response):
            with self.assertRaisesRegex(ValueError, "같은 작업량"):
                spec_ngram.run(lambda i: "same prompt", 1, 1, 6, "http://localhost")
        response.update(completion_tokens=6, stream_done=False)
        with patch("session05_execution.code.spec_ngram.generate", return_value=response):
            with self.assertRaisesRegex(ValueError, "같은 작업량"):
                spec_ngram.run(lambda i: "same prompt", 1, 1, 6, "http://localhost")

    def test_output_hashes_and_cross_arm_divergence_are_reported(self):
        baseline = [{"n": 6, "first_chunk_tokens": 1, "output_sha256": "a" * 64,
                     "prompt_sha256": "p" * 64, "text": "raw output\nwith whitespace  "}]
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "nested" / "outputs.jsonl"
            matching = spec_ngram.save_outputs(path, "off", "repetitive", 1, baseline)
            self.assertEqual(matching["output_mismatch_count"], 0)
            self.assertEqual(matching["output_comparisons"], 0)
            self.assertIsNone(matching["output_match_percent"])
            changed = [dict(baseline[0], output_sha256="b" * 64)]
            divergent = spec_ngram.save_outputs(path, "ngram", "repetitive", 1, changed)
            self.assertEqual(divergent["output_mismatch_count"], 1)
            self.assertEqual(divergent["output_comparisons"], 1)
            self.assertEqual(divergent["output_match_percent"], 0.0)
            saved = [json.loads(line) for line in path.read_text().splitlines()]
            self.assertEqual(len(saved), 2)
            self.assertEqual(saved[0]["request_index"], 0)
            self.assertEqual(saved[0]["text"], "raw output\nwith whitespace  ")
            self.assertIn("b" * 64, path.read_text())

    def test_incomplete_cross_arm_pairs_are_rejected(self):
        baseline = [{"n": 6, "first_chunk_tokens": 1, "output_sha256": "a" * 64,
                     "prompt_sha256": "p" * 64, "text": "output"}]
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "outputs.jsonl"
            spec_ngram.save_outputs(path, "off", "repetitive", 1, baseline)
            two_candidates = [baseline[0], dict(baseline[0])]
            with self.assertRaisesRegex(ValueError, "비교 짝"):
                spec_ngram.save_outputs(path, "ngram", "repetitive", 1, two_candidates)

    def test_prompt_or_work_mismatch_is_still_rejected(self):
        baseline = [{"n": 6, "first_chunk_tokens": 1, "output_sha256": "a" * 64,
                     "prompt_sha256": "p" * 64, "text": "output"}]
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "outputs.jsonl"
            spec_ngram.save_outputs(path, "off", "repetitive", 1, baseline)
            changed = [dict(baseline[0], prompt_sha256="q" * 64)]
            with self.assertRaisesRegex(ValueError, "입력 또는 작업량"):
                spec_ngram.save_outputs(path, "ngram", "repetitive", 1, changed)

    def test_cli_saves_output_evidence_next_to_summary(self):
        def fake_generate(**kwargs):
            return {
                "e2e": 1.0,
                "ttft": 0.1,
                "completion_tokens": kwargs["max_new_tokens"],
                "first_chunk_tokens": 1,
                "itls": [0.1],
                "text": "abcdef",
                "stream_done": True,
            }
        with tempfile.TemporaryDirectory() as temp:
            out = Path(temp) / "s05_spec.csv"
            argv = ["spec_ngram.py", "--tag", "off", "--concurrency", "1",
                    "--max-new-tokens", "6", "--out", str(out)]
            with patch.object(sys, "argv", argv), patch(
                    "session05_execution.code.spec_ngram.generate", side_effect=fake_generate):
                spec_ngram.main()
            evidence = out.with_name("s05_spec_outputs.jsonl")
            self.assertTrue(evidence.exists())
            self.assertEqual(len(evidence.read_text().splitlines()), 8)
            with out.open(newline="") as stream:
                rows = list(csv.DictReader(stream))
            self.assertEqual(len(rows), 2)
            self.assertEqual(rows[0]["first_chunk_tokens_median"], "1.0")


if __name__ == "__main__":
    unittest.main()
