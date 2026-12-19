#!/usr/bin/env python3
"""Offline tests for the n8n workflow, GitHub Action runner and published bundle."""
from __future__ import annotations

import csv
import importlib.util
import json
import os
import pathlib
import subprocess
import sys
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

ROOT = pathlib.Path(__file__).resolve().parent.parent
WORKFLOW_PATH = ROOT / "workflows" / "porto-open-data-datasets.json"
ACTOR_URL = "https://apify.com/benthepythondev/porto-open-data-scraper"
RUNNER_PATH = ROOT / "scripts" / "run_porto_datasets.py"


def load_runner():
    spec = importlib.util.spec_from_file_location("run_porto_datasets", RUNNER_PATH)
    module = importlib.util.module_from_spec(spec)
    assert spec and spec.loader
    spec.loader.exec_module(module)
    return module


class WorkflowBundleTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.workflow = json.loads(WORKFLOW_PATH.read_text(encoding="utf-8"))
        cls.nodes = {node["name"]: node for node in cls.workflow["nodes"]}
        cls.runner = load_runner()

    def test_workflow_shape(self):
        self.assertEqual(
            self.workflow["name"],
            "Send daily Porto open datasets digest to Slack and Sheets",
        )
        self.assertFalse(self.workflow["active"])
        self.assertEqual(self.workflow["settings"]["executionOrder"], "v1")
        expected = {
            "Daily schedule",
            "Set search settings",
            "Run Porto Open Data Scraper",
            "Filter new datasets and build digest",
            "Send Slack digest",
            "Split dataset rows",
            "Append to Google Sheets",
        }
        self.assertTrue(expected.issubset(self.nodes))
        self.assertEqual(
            self.workflow["connections"]["Daily schedule"]["main"][0][0]["node"],
            "Set search settings",
        )
        self.assertEqual(
            self.workflow["connections"]["Set search settings"]["main"][0][0]["node"],
            "Run Porto Open Data Scraper",
        )
        self.assertEqual(
            self.workflow["connections"]["Run Porto Open Data Scraper"]["main"][0][0]["node"],
            "Filter new datasets and build digest",
        )
        targets = [
            row["node"]
            for row in self.workflow["connections"]["Filter new datasets and build digest"]["main"][0]
        ]
        self.assertEqual(targets, ["Send Slack digest", "Split dataset rows"])
        self.assertEqual(
            self.workflow["connections"]["Split dataset rows"]["main"][0][0]["node"],
            "Append to Google Sheets",
        )

    def test_notes_and_no_embedded_credentials(self):
        notes = [node for node in self.workflow["nodes"] if node["type"] == "n8n-nodes-base.stickyNote"]
        self.assertGreaterEqual(len(notes), 4)
        all_text = json.dumps(self.workflow)
        self.assertIn(ACTOR_URL, all_text)
        self.assertNotIn('"credentials"', all_text)
        self.assertNotIn("apify_api_", all_text)
        self.assertIn("Authorization: Bearer YOUR_APIFY_TOKEN", all_text)
        for node in self.workflow["nodes"]:
            self.assertIn("position", node)
            self.assertIn("typeVersion", node)

    def test_set_node_matches_actor_inputs(self):
        assignments = {
            row["name"]: row
            for row in self.nodes["Set search settings"]["parameters"]["assignments"]["assignments"]
        }
        expected = {
            "query": "string",
            "maxResults": "number",
            "organization": "string",
            "slackWebhookUrl": "string",
        }
        for name, value_type in expected.items():
            self.assertIn(name, assignments)
            self.assertEqual(assignments[name]["type"], value_type)
        self.assertEqual(assignments["query"]["value"], "")
        self.assertEqual(assignments["organization"]["value"], "")

    def test_http_node_maps_inputs_to_actor(self):
        params = self.nodes["Run Porto Open Data Scraper"]["parameters"]
        self.assertEqual(
            params["url"],
            "https://api.apify.com/v2/acts/benthepythondev~porto-open-data-scraper/run-sync-get-dataset-items",
        )
        self.assertEqual(params["method"], "POST")
        self.assertEqual(params["authentication"], "genericCredentialType")
        self.assertEqual(params["genericAuthType"], "httpHeaderAuth")
        body = params["body"]
        self.assertTrue(body.startswith("={{ JSON.stringify("))
        for field in ("query", "maxResults"):
            self.assertIn(field, body)

    def test_code_node_harness(self):
        proc = subprocess.run(
            ["node", str(ROOT / "tests" / "workflow_code_harness.mjs")],
            cwd=ROOT,
            text=True,
            capture_output=True,
            timeout=60,
        )
        self.assertEqual(proc.returncode, 0, proc.stderr or proc.stdout)
        self.assertIn("all checks passed", proc.stdout)

    def test_runner_build_and_parse(self):
        self.assertEqual(self.runner.build_input(max_results=25), {"query": "", "maxResults": 25})
        self.assertEqual(
            self.runner.build_input(query=" mobilidade ", max_results=5),
            {"query": "mobilidade", "maxResults": 5},
        )
        for bad in (
            {"query": "x" * 201, "max_results": 10},
            {"query": "mobilidade", "max_results": 0},
            {"query": "mobilidade", "max_results": 1001},
            {"query": "mobilidade", "max_results": "abc"},
        ):
            with self.assertRaises(ValueError):
                self.runner.build_input(**bad)
        rows = [
            {
                "id": "dataset-b",
                "name": "b",
                "title": "B dataset",
                "organization_title": "Município do Porto",
                "organization_name": "municipio-do-porto",
                "tags_name": "Mobilidade",
                "resources_name": "CSV file",
                "resources_url": "http://https://dadosabertos.cm-porto.pt/a.csv",
                "url": "https://dadosabertos.cm-porto.pt/dataset/b",
                "description": "Org description",
                "type": "dataset",
                "source": "Porto Open Data",
                "scraped_at": "2026-12-18T03:59:10+00:00",
            },
            {"status": "no_results"},
            {
                "id": "dataset-a",
                "name": "a",
                "title": "A dataset",
                "organization_name": "stcp",
                "url": "https://dadosabertos.cm-porto.pt/dataset/a",
            },
            {"id": "dataset-b", "name": "dup"},
            {"name": ""},
        ]
        datasets = self.runner.parse_datasets(rows)
        self.assertEqual([row["dataset_id"] for row in datasets], ["dataset-b", "dataset-a"])
        first = datasets[0]
        self.assertEqual(first["publisher"], "Município do Porto")
        self.assertEqual(first["publisher_slug"], "municipio-do-porto")
        self.assertEqual(first["tag"], "Mobilidade")
        self.assertEqual(first["resource_name"], "CSV file")
        self.assertEqual(first["resource_url"], "https://dadosabertos.cm-porto.pt/a.csv")
        self.assertEqual(first["dataset_url"], "https://dadosabertos.cm-porto.pt/dataset/b")
        self.assertEqual(first["dataset_type"], "dataset")
        second = datasets[1]
        self.assertEqual(second["publisher"], "stcp")
        self.assertEqual(second["title"], "A dataset")
        filtered = self.runner.parse_datasets(rows, organization="STCP")
        self.assertEqual([row["dataset_id"] for row in filtered], ["dataset-a"])
        wrapped = self.runner.parse_datasets({"data": [rows[2]]})
        self.assertEqual(len(wrapped), 1)
        fallback = self.runner.parse_datasets([{"id": "only-id", "name": "only-name"}])
        self.assertEqual(fallback[0]["publisher"], "Unknown organization")
        self.assertEqual(fallback[0]["title"], "only-name")
        self.assertEqual(fallback[0]["dataset_url"], "https://dadosabertos.cm-porto.pt/dataset/only-name")

    def test_runner_format_digest(self):
        rows = json.loads((ROOT / "examples" / "real-run.json").read_text(encoding="utf-8"))
        datasets = self.runner.parse_datasets(rows)
        self.assertEqual(len(datasets), 5)
        digest = self.runner.format_digest(datasets)
        self.assertIn("Porto open data datasets: 5 new datasets", digest)
        self.assertIn("1. Condicionamentos não programados", digest)
        self.assertIn("Município do Porto | tag: Condicionamentos", digest)
        self.assertIn("Resource: Condicionamento não programados", digest)
        self.assertIn("Horários, paragens e rotas da STCP", digest)
        self.assertIn(ACTOR_URL, digest)
        single = self.runner.format_digest([datasets[0]])
        self.assertIn("Porto open data datasets: 1 new dataset", single)
        self.assertIn("Porto open data datasets: 0 new datasets", self.runner.format_digest([]))

    def test_runner_apply_seen(self):
        datasets = [{"dataset_id": "a"}, {"dataset_id": "b"}]
        now = 1_800_000_000.0
        fresh, state = self.runner.apply_seen(
            datasets,
            {"old": now - 40 * 24 * 60 * 60, "a": now - 100},
            dedupe_days=30,
            only_new=True,
            now=now,
        )
        self.assertEqual([row["dataset_id"] for row in fresh], ["b"])
        self.assertNotIn("old", state)
        self.assertEqual(state["a"], now - 100)
        self.assertEqual(state["b"], now)
        same, same_state = self.runner.apply_seen(datasets, state, now=now + 10)
        self.assertEqual(same, [])
        self.assertEqual(same_state["a"], now - 100)
        all_rows, untouched = self.runner.apply_seen(datasets, state, only_new=False, now=now + 10)
        self.assertEqual(len(all_rows), 2)
        self.assertEqual(untouched, state)

    def test_cli_dry_run(self):
        proc = subprocess.run(
            [
                sys.executable,
                str(RUNNER_PATH),
                "--dry-run",
                "--query",
                "mobilidade",
                "--max-results",
                "15",
                "--organization",
                "municipio-do-porto",
                "--only-new",
            ],
            cwd=ROOT,
            text=True,
            capture_output=True,
            timeout=60,
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        data = json.loads(proc.stdout)
        self.assertEqual(data["input"], {"query": "mobilidade", "maxResults": 15})
        self.assertEqual(
            data["filters"],
            {"organization": "municipio-do-porto", "onlyNew": True, "dedupeDays": 30},
        )

    def _serve(self, handler_cls):
        server = ThreadingHTTPServer(("127.0.0.1", 0), handler_cls)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        return server

    def test_cli_against_mock_apify_endpoint(self):
        captured = {}
        rows = json.loads((ROOT / "examples" / "real-run.json").read_text(encoding="utf-8"))

        class Handler(BaseHTTPRequestHandler):
            def do_POST(self):
                length = int(self.headers.get("Content-Length", "0"))
                captured["path"] = self.path
                captured["auth"] = self.headers.get("Authorization")
                captured["probe"] = self.headers.get("X-IE-Probe")
                captured["body"] = json.loads(self.rfile.read(length).decode("utf-8"))
                payload = json.dumps(rows).encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(payload)))
                self.end_headers()
                self.wfile.write(payload)

            def log_message(self, *args):
                pass

        server = self._serve(Handler)
        try:
            with tempfile.TemporaryDirectory() as tmp:
                out_path = pathlib.Path(tmp) / "datasets.json"
                csv_path = pathlib.Path(tmp) / "datasets.csv"
                state_path = pathlib.Path(tmp) / "seen.json"
                gh_path = pathlib.Path(tmp) / "github-output.txt"
                env = {k: v for k, v in os.environ.items() if k != "APIFY_TOKEN"}
                proc = subprocess.run(
                    [
                        sys.executable,
                        str(RUNNER_PATH),
                        "--token",
                        "test-token",
                        "--endpoint",
                        f"http://127.0.0.1:{server.server_port}/run-sync-get-dataset-items",
                        "--query",
                        "mobilidade",
                        "--max-results",
                        "3",
                        "--organization",
                        "municipio",
                        "--only-new",
                        "--state-path",
                        str(state_path),
                        "--output",
                        str(out_path),
                        "--csv-output",
                        str(csv_path),
                        "--github-output",
                        str(gh_path),
                        "--probe",
                    ],
                    cwd=ROOT,
                    text=True,
                    capture_output=True,
                    timeout=60,
                    env=env,
                )
                self.assertEqual(proc.returncode, 0, proc.stderr)
                self.assertEqual(captured["auth"], "Bearer test-token")
                self.assertEqual(captured["probe"], "1")
                self.assertIn("timeout=300", captured["path"])
                self.assertEqual(captured["body"], {"query": "mobilidade", "maxResults": 3})
                written = json.loads(out_path.read_text(encoding="utf-8"))
                self.assertEqual(len(written), 4)
                self.assertEqual(written[0]["dataset_id"], rows[0]["id"])
                with csv_path.open(encoding="utf-8", newline="") as handle:
                    csv_rows = list(csv.DictReader(handle))
                self.assertEqual(len(csv_rows), 4)
                self.assertEqual(csv_rows[0]["publisher"], "Município do Porto")
                seen = json.loads(state_path.read_text(encoding="utf-8"))
                self.assertEqual(len(seen), 4)
                gh_text = gh_path.read_text(encoding="utf-8")
                self.assertIn("count=4", gh_text)
                self.assertIn("output_path=", gh_text)
                self.assertIn("PORTO_EOF", gh_text)

                second = subprocess.run(
                    [
                        sys.executable,
                        str(RUNNER_PATH),
                        "--token",
                        "test-token",
                        "--endpoint",
                        f"http://127.0.0.1:{server.server_port}/run-sync-get-dataset-items",
                        "--organization",
                        "municipio",
                        "--only-new",
                        "--state-path",
                        str(state_path),
                        "--output",
                        str(out_path),
                        "--csv-output",
                        str(csv_path),
                    ],
                    cwd=ROOT,
                    text=True,
                    capture_output=True,
                    timeout=60,
                    env=env,
                )
                self.assertEqual(second.returncode, 0, second.stderr)
                self.assertEqual(json.loads(out_path.read_text(encoding="utf-8")), [])
                self.assertIn("Porto open data datasets: 0 new datasets", second.stdout)
        finally:
            server.shutdown()
            server.server_close()

    def test_cli_reports_http_failure(self):
        class Handler(BaseHTTPRequestHandler):
            def do_POST(self):
                payload = b'{"error":{"message":"actor failed"}}'
                self.send_response(500)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(payload)))
                self.end_headers()
                self.wfile.write(payload)

            def log_message(self, *args):
                pass

        server = self._serve(Handler)
        try:
            proc = subprocess.run(
                [
                    sys.executable,
                    str(RUNNER_PATH),
                    "--token",
                    "test-token",
                    "--endpoint",
                    f"http://127.0.0.1:{server.server_port}/run-sync-get-dataset-items",
                ],
                cwd=ROOT,
                text=True,
                capture_output=True,
                timeout=60,
            )
            self.assertEqual(proc.returncode, 1)
            self.assertIn("HTTP 500", proc.stderr)
        finally:
            server.shutdown()
            server.server_close()

    def test_committed_real_run_and_snapshot(self):
        rows = json.loads((ROOT / "examples" / "real-run.json").read_text(encoding="utf-8"))
        self.assertEqual(len(rows), 5)
        required = {
            "id",
            "name",
            "title",
            "organization_name",
            "organization_title",
            "tags_name",
            "resources_name",
            "resources_url",
            "url",
            "source",
            "scraped_at",
        }
        for row in rows:
            self.assertTrue(required.issubset(row), required - set(row))
            self.assertNotEqual(row.get("status"), "no_results")
        titles = {row["title"] for row in rows}
        self.assertIn("Condicionamentos não programados", titles)
        self.assertIn("Horários, paragens e rotas da STCP", titles)
        input_data = json.loads((ROOT / "examples" / "input-real-run.json").read_text(encoding="utf-8"))
        self.assertEqual(input_data, {"query": "", "maxResults": 5})
        snapshot = json.loads((ROOT / "data" / "actor.json").read_text(encoding="utf-8"))
        self.assertEqual(snapshot["actor"], "benthepythondev/porto-open-data-scraper")
        self.assertEqual(snapshot["actor_id"], "8DX71avzTMDT29uzb")
        self.assertEqual(snapshot["store_url"], ACTOR_URL)
        prices = {event["event"]: event["price_usd"] for event in snapshot["pricing_events"]}
        self.assertIn("apify-default-dataset-item", prices)
        self.assertEqual(prices["apify-default-dataset-item"], 0.0025)
        self.assertEqual(prices["apify-actor-start"], 0.00005)

    def test_docs_and_metadata(self):
        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        self.assertIn("n8n", readme)
        self.assertIn(ACTOR_URL, readme)
        self.assertIn("Import from File", readme)
        self.assertIn("Authorization: Bearer", readme)
        self.assertIn("GitHub Action", readme)
        self.assertIn("FAQ", readme)
        self.assertIn("municipio-do-porto", readme)
        llms = (ROOT / "llms.txt").read_text(encoding="utf-8")
        self.assertIn("n8n", llms)
        self.assertIn(ACTOR_URL, llms)
        action = (ROOT / "action.yml").read_text(encoding="utf-8")
        self.assertIn("using: composite", action)
        self.assertIn("apify_token", action)
        self.assertIn("github.action_path", action)
        self.assertIn("output_path", action)
        self.assertIn("csv_path", action)
        self.assertIn("organization", action)
        listing = (ROOT / "docs" / "listing-research.md").read_text(encoding="utf-8")
        for heading in (
            "# Listing research:",
            "## Search terms",
            "## Rivals",
            "## Applied",
            "## Feature baseline",
            "## AI search",
        ):
            self.assertIn(heading, listing)
        launch = (ROOT / "docs" / "launch-plan.md").read_text(encoding="utf-8")
        for heading in ("# Launch week:", "## Day 1", "## Day 2-3", "## Day 4-7", "## Measure"):
            self.assertIn(heading, launch)
        for path in ROOT.rglob("*"):
            if not path.is_file() or ".git" in path.parts or "tests" in path.parts:
                continue
            text = path.read_text(encoding="utf-8", errors="ignore")
            for bad in (
                "github.io",
                "stripe.com",
                "gumroad.com",
                "rapidapi.com",
                "paypal.com",
                "lemonsqueezy",
                "apify_api_",
                "listingrail",
            ):
                self.assertNotIn(bad, text.lower(), f"{bad} in {path.relative_to(ROOT)}")
            if path.suffix != ".json":
                self.assertNotIn("\u2014", text, f"em dash in {path.relative_to(ROOT)}")
                self.assertNotIn("\u2013", text, f"en dash in {path.relative_to(ROOT)}")


if __name__ == "__main__":
    unittest.main()
