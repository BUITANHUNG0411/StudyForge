"""Offline tests for the local HTTP/SSE API around the pipeline."""
import http.client
import json
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest import mock

import backends
from api import server as api_server
from api.server import ApiError, ApiServer
from pipeline import run as pipeline_run
from pipeline import cancellation, contracts

ROOT = Path(__file__).resolve().parents[1]
V8 = ROOT / "tests" / "fixtures" / "vi_gpio_v8_live"


def make_response(raw):
    summary = json.loads((V8 / "summary.json").read_text(encoding="utf-8"))
    return {
            "text": raw, "session_id": "recorded-api-stage2",
            "context_window": summary["context_window"],
            "model": summary["requested_model"],
            "requested_model": summary["requested_model"],
            "actual_model": None, "provider": None, "models_seen": [],
            "tokens": summary["tokens"], "cost": summary["reported_cost"],
            "usage_reported": summary["tokens_reported"],
            "cost_reported": summary["cost_reported"],
            "auxiliary_requests": None, "elapsed_s": 0.1,
    }


def fixture_response():
    return make_response((V8 / "attempt0.raw.txt").read_text(encoding="utf-8"))


simple_raw = '<<<BLOCKS\n{"blocks":[{"id":"b","type":"theory","provenance":"source","text":"Source text."}]}\nBLOCKS>>>'


class FakeAdapter:
    NAME = "fake"
    EXECUTABLE = "fake-cli"
    DISPLAY_NAME = "Fake"
    CONTEXT_FLOOR = 10000

    def __init__(self, *, release=None, started=None):
        self.release = release
        self.started = started
        self.calls = []
        self.response = make_response(simple_raw)
        self.fail_message = None
        self.progress = None
        self.available = None

    def detect(self):
        return {"installed": True, "version": "9.9.9", "logged_in": True,
                "executable": "/fake/opencode", "error": None}

    def list_models(self):
        return ["model-x"]

    def available_models(self):
        return self.available

    def context_window(self, model, log=print):
        return 10000

    def run(self, prompt, lesson_files=None, cancel=None, *, model, tools="",
            timeout, log=print, on_start=None, on_progress=None):
        self.calls.append(model)
        if self.started is not None:
            self.started.set()
        if on_start is not None:
            on_start()
        if on_progress is not None:
            for info in self.progress or []:
                on_progress(info)
        if self.release is not None:
            while not self.release.wait(0.01):
                cancellation.check()
        cancellation.check()
        if self.fail_message is not None:
            raise RuntimeError(self.fail_message)
        return dict(self.response)


class ApiTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.inputs = self.root / "inputs"
        self.inputs.mkdir()
        self.lesson = self.inputs / "lesson.md"
        self.lesson.write_text("# Lesson\nSource text.\n", encoding="utf-8")
        self.outputs = self.root / "runs"
        self.fake = FakeAdapter()
        self.registry = mock.patch.dict(backends.ADAPTERS, {"fake": self.fake}, clear=True)
        self.registry.start()
        self.addCleanup(self.registry.stop)
        self.api = ApiServer(token="test-token", input_roots=[self.inputs], development=True,
                             output_root=self.outputs)
        self.httpd = self.api.make_server(port=0)
        self.port = self.httpd.server_address[1]
        self.thread = threading.Thread(target=self.httpd.serve_forever, daemon=True)
        self.thread.start()

        def stop():
            self.httpd.shutdown()
            self.httpd.server_close()
            self.api.manager.close()
        self.addCleanup(stop)

    def request(self, method, path, *, token="test-token", body=None):
        conn = http.client.HTTPConnection("127.0.0.1", self.port, timeout=10)
        headers = {}
        if token is not None:
            headers["Authorization"] = f"Bearer {token}"
        payload = None
        if body is not None:
            payload = json.dumps(body).encode("utf-8")
            headers["Content-Type"] = "application/json"
        conn.request(method, path, payload, headers)
        response = conn.getresponse()
        data = response.read()
        status = response.status
        response_headers = dict(response.getheaders())
        conn.close()
        parsed = json.loads(data.decode("utf-8")) if data else None
        return status, parsed, response_headers

    def assert_contract(self, value, definition):
        if definition == "blocks.v2.schema.json":
            self.assertEqual(contracts.document_errors(value), [])
        else:
            self.assertEqual(contracts.errors(value, "api.v1.schema.json", definition), [])

    def read_events(self, run_id):
        conn = http.client.HTTPConnection("127.0.0.1", self.port, timeout=10)
        conn.request("GET", f"/runs/{run_id}/events",
                     headers={"Authorization": "Bearer test-token"})
        response = conn.getresponse()
        self.assertEqual(response.status, 200)
        self.assertTrue(response.getheader("Content-Type").startswith("text/event-stream"))
        events = []
        raw = response.read().decode("utf-8")
        conn.close()
        for block in raw.strip().split("\n\n"):
            fields = {}
            for line in block.splitlines():
                if line.startswith("data: "):
                    fields["data"] = json.loads(line[6:])
                elif line.startswith("event: "):
                    fields["event"] = line[7:]
                elif line.startswith("id: "):
                    fields["id"] = int(line[4:])
            if "data" in fields:
                self.assertEqual(fields["event"], fields["data"]["kind"])
                self.assertEqual(fields["id"], fields["data"]["seq"])
                self.assertEqual(fields["data"], json.loads(block.split("data: ", 1)[1]))
                self.assert_contract(fields["data"], "event")
                events.append(fields["data"])
        return events

    def wait_run(self, run_id, terminal=True):
        deadline = time.time() + 5
        while time.time() < deadline:
            status, body, _ = self.request("GET", f"/runs/{run_id}")
            self.assertEqual(status, 200)
            run = body["run"]
            if not terminal or run["status"] in ("succeeded", "succeeded_with_errors", "failed", "cancelled"):
                return run
            time.sleep(0.01)
        self.fail("run did not finish")

    def test_health_requires_token_and_returns_contract(self):
        status, body, _ = self.request("GET", "/health", token=None)
        self.assertEqual(status, 401)
        self.assert_contract(body, "error")
        status, body, _ = self.request("GET", "/health", token="wrong")
        self.assertEqual(status, 401)
        self.assert_contract(body, "error")
        status, body, headers = self.request("GET", "/health")
        self.assertEqual(status, 200)
        self.assertEqual(body, {"schema_version": 1, "status": "ok"})
        self.assert_contract(body, "health")
        self.assertNotIn("Access-Control-Allow-Origin", headers)

    def test_non_local_bind_is_refused(self):
        other = ApiServer(token="t", input_roots=[self.inputs], development=True,
                          output_root=self.outputs)
        try:
            for host in ("0.0.0.0", "localhost", "::", "192.168.1.5"):
                with self.subTest(host=host), self.assertRaisesRegex(ValueError, "127.0.0.1"):
                    other.make_server(host=host)
        finally:
            other.manager.close()

    def test_path_outside_allowed_inputs_and_disabled_local_paths_rejected(self):
        outside = self.root / "outside.md"
        outside.write_text("# Outside\n", encoding="utf-8")
        status, body, _ = self.request("POST", "/runs", body={
            "schema_version": 1, "path": str(outside),
            "adapter": "fake", "model": "model-x", "mode": "full"})
        self.assertEqual(status, 403)
        self.assert_contract(body, "error")
        self.assertEqual(body["error"]["code"], "path_not_allowed")
        self.assertEqual(self.api.manager.runs(), [])

        disabled = ApiServer(token="test-token", input_roots=[self.inputs], development=False,
                             output_root=self.outputs)
        try:
            with self.assertRaisesRegex(ApiError, "local lesson paths"):
                disabled.start_run({"schema_version": 1, "path": str(self.lesson),
                                    "adapter": "fake", "model": "model-x", "mode": "full"})
        finally:
            disabled.manager.close()

    def test_progress_events_are_streamed_with_measured_counts(self):
        self.fake.progress = [
            {"output_chars": 512, "tokens": None, "tokens_reported": False},
            {"output_chars": 900, "tokens": {"input": 10, "output": 4}, "tokens_reported": True},
        ]
        status, body, _ = self.request("POST", "/runs", body={
            "schema_version": 1, "path": str(self.lesson),
            "adapter": "fake", "model": "model-x", "mode": "full"})
        self.assertEqual(status, 202)
        events = self.read_events(body["run"]["run_id"])
        self.assertEqual(events[-1]["kind"], "done")
        generate = [event for event in events
                    if event.get("step") == "generate" and event["kind"] in ("step", "progress")]
        self.assertEqual(generate[0]["kind"], "step")
        self.assertEqual(generate[0]["status"], "running")
        progress = [event for event in generate if event["kind"] == "progress"]
        measured = [event for event in progress if "output_chars" in event]
        self.assertEqual([event["output_chars"] for event in measured], [512, 900])
        self.assertIsNone(measured[0]["tokens"])
        self.assertFalse(measured[0]["tokens_reported"])
        self.assertEqual(measured[1]["tokens"], {"input": 10, "output": 4})
        self.assertTrue(measured[1]["tokens_reported"])
        self.assertIn("duration_s", measured[0])
        self.assertTrue(all(event.get("parts_total") == 1 for event in progress))
        self.assertTrue(any(event.get("parts_running") == 1 for event in progress))
        self.assertTrue(any(event.get("parts_done") == 1 for event in progress))
        self.assertTrue(all(isinstance(event.get("parts"), list) and event["parts"][0]["elapsed_s"] is not None
                            for event in progress if event["parts"][0]["status"] != "pending"))

    def test_adapters_endpoint_lists_registry_models(self):
        status, body, _ = self.request("GET", "/adapters")
        self.assertEqual(status, 200)
        self.assert_contract(body, "adapters")
        self.assertEqual(body["adapters"], [{
            "adapter": "fake", "installed": True, "version": "9.9.9",
            "logged_in": True, "models": ["model-x"],
            "signed_in_providers": None, "error": None,
        }])

    def test_adapters_endpoint_puts_configured_defaults_first(self):
        with mock.patch.object(self.fake, "list_models", return_value=["alpha", "configured", "zeta"]), \
                mock.patch.object(ApiServer, "_config", return_value={
                    "backend": {"adapter": "fake", "model": "configured"},
                    "api": {"max_body_bytes": 1_000_000},
                }):
            status, body, _ = self.request("GET", "/adapters")
        self.assertEqual(status, 200)
        self.assert_contract(body, "adapters")
        self.assertEqual(body["adapters"][0]["models"], ["configured", "alpha", "zeta"])
        self.assertIsNone(body["adapters"][0]["signed_in_providers"])

    def test_adapters_endpoint_merges_available_models_and_reports_signed_in_providers(self):
        self.fake.available = ["custom/model", "zeta/z"]
        with mock.patch.object(self.fake, "list_models", return_value=["alpha/a", "zeta/z"]):
            status, body, _ = self.request("GET", "/adapters")
        self.assertEqual(status, 200)
        self.assert_contract(body, "adapters")
        row = body["adapters"][0]
        self.assertEqual(row["models"], ["alpha/a", "custom/model", "zeta/z"])
        self.assertEqual(row["signed_in_providers"], ["custom", "zeta"])

    def test_start_events_result_and_real_blocks_json(self):
        status, body, _ = self.request("POST", "/runs", body={
            "schema_version": 1, "path": str(self.lesson),
            "adapter": "fake", "model": "model-x", "mode": "full"})
        self.assertEqual(status, 202)
        self.assert_contract(body, "run_response")
        run_id = body["run"]["run_id"]
        self.assertEqual(body["run"]["lesson"], "lesson.md")
        self.assertFalse(body["run"]["result_available"])
        events = self.read_events(run_id)
        kinds = [event["kind"] for event in events]
        self.assertEqual(kinds[0], "queued")
        self.assertIn("started", kinds)
        self.assertEqual(kinds[-1], "done")
        self.assertEqual(kinds.count("done"), 1)
        self.assertIn("step", kinds)
        self.assertTrue(all(event["run_id"] == run_id for event in events))
        self.assertEqual([event["seq"] for event in events], list(range(len(events))))

        run = self.wait_run(run_id)
        self.assertEqual(run["status"], "succeeded")
        self.assertTrue(run["result_available"])
        self.assertEqual(run["warnings"], [])
        status, listed, _ = self.request("GET", "/runs")
        self.assertEqual(status, 200)
        self.assert_contract(listed, "runs_response")
        self.assertEqual([item["run_id"] for item in listed["runs"]], [run_id])
        status, result, _ = self.request("GET", f"/runs/{run_id}/result")
        self.assertEqual(status, 200)
        self.assert_contract(result, "run_result")
        self.assert_contract(result["blocks"], "blocks.v2.schema.json")
        self.assertEqual(result["warnings"], [])
        self.assertEqual(result["warning_entries"], [])
        prompt_event = next(event for event in events if event.get("step") == "prompt" and event.get("status") == "done")
        self.assertEqual(prompt_event["profile"], "general")
        self.assertEqual(prompt_event["profile_reason_code"], "no_code_signals")
        self.assertEqual(run["warning_entries"], [])
        run_dirs = [path for path in self.outputs.rglob("summary.json")]
        self.assertEqual(len(run_dirs), 1)
        summary = json.loads(run_dirs[0].read_text(encoding="utf-8"))
        self.assertEqual(summary["profile_reason_code"], "no_code_signals")
        self.assertEqual(summary["warning_entries"], [])
        files = list(self.outputs.rglob("blocks.json"))
        self.assertEqual(len(files), 1)
        self.assertEqual(json.loads(files[0].read_text(encoding="utf-8")), result["blocks"])
        status, again, _ = self.request("POST", f"/runs/{run_id}/cancel")
        self.assertEqual(status, 202)
        self.assert_contract(again, "run_response")
        self.assertEqual(again["run"]["status"], "succeeded")

    def test_recorded_response_produces_validated_blocks_json(self):
        self.fake.response = fixture_response()
        recorded_lesson = self.inputs / "recorded"
        shutil.copytree(V8 / "lesson", recorded_lesson)
        status, body, _ = self.request("POST", "/runs", body={
            "schema_version": 1, "path": str(recorded_lesson / "lesson.md"),
            "adapter": "fake", "model": "model-x", "mode": "full"})
        self.assertEqual(status, 202)
        run_id = body["run"]["run_id"]
        events = self.read_events(run_id)
        self.assertEqual(events[-1]["kind"], "done")
        status, result, _ = self.request("GET", f"/runs/{run_id}/result")
        self.assertEqual(status, 200)
        self.assert_contract(result, "run_result")
        self.assert_contract(result["blocks"], "blocks.v2.schema.json")
        self.assertTrue(result["blocks"]["blocks"])
        self.assertTrue(any("missing or unusable asset" in warning for warning in result["warnings"]))
        self.assertIn({"code": "missing_asset", "detail": "assets/board-photo.png"},
                      result["warning_entries"])
        warning_events = [event for event in events if event["kind"] == "warning"]
        self.assertTrue(any(event.get("warning_entries") == [
            {"code": "missing_asset", "detail": "assets/board-photo.png"}] for event in warning_events))
        read_event = next(event for event in events if event.get("step") == "read" and event.get("status") == "done")
        self.assertIn({"code": "missing_asset", "detail": "assets/board-photo.png"},
                      read_event["warning_entries"])
        validate_event = next(event for event in events if event.get("step") == "validate" and event.get("status") == "done")
        self.assertTrue(all("code" in entry for entry in validate_event["warning_entries"]))
        summary = json.loads(next(self.outputs.rglob("summary.json")).read_text(encoding="utf-8"))
        self.assertIn({"code": "missing_asset", "detail": "assets/board-photo.png"},
                      summary["warning_entries"])
        self.assertEqual(summary["profile_reason_code"], "embedded_signals")
        conn = http.client.HTTPConnection("127.0.0.1", self.port, timeout=10)
        conn.request("GET", f"/runs/{run_id}/assets/assets/led-circuit.svg",
                     headers={"Authorization": "Bearer test-token"})
        response = conn.getresponse()
        asset = response.read()
        self.assertEqual(response.status, 200)
        self.assertEqual(response.getheader("Content-Type"), "image/svg+xml")
        self.assertEqual(response.getheader("X-Content-Type-Options"), "nosniff")
        self.assertIn(b"<svg", asset)
        conn.close()
        for bad_path in (f"/runs/{run_id}/assets/../meta.json",
                         f"/runs/{run_id}/assets/missing.png",
                         f"/runs/{run_id}/assets/assets%2F..%2Fmeta.json"):
            with self.subTest(path=bad_path):
                conn = http.client.HTTPConnection("127.0.0.1", self.port, timeout=10)
                conn.request("GET", bad_path, headers={"Authorization": "Bearer test-token"})
                response = conn.getresponse()
                data = response.read()
                conn.close()
                self.assertEqual(response.status, 404)
                self.assert_contract(json.loads(data.decode("utf-8")), "error")
        files = list(self.outputs.rglob("blocks.json"))
        self.assertEqual(len(files), 1)
        self.assertEqual(json.loads(files[0].read_text(encoding="utf-8")), result["blocks"])

    def test_persisted_history_scan_result_assets_and_guarded_delete(self):
        self.fake.response = fixture_response()
        recorded_lesson = self.inputs / "recorded"
        shutil.copytree(V8 / "lesson", recorded_lesson)
        status, body, _ = self.request("POST", "/runs", body={
            "schema_version": 1, "path": str(recorded_lesson / "lesson.md"),
            "adapter": "fake", "model": "model-x", "mode": "full"})
        self.assertEqual(status, 202)
        original_id = body["run"]["run_id"]
        self.assertEqual(self.wait_run(original_id)["status"], "succeeded")
        original_result = self.request("GET", f"/runs/{original_id}/result")[1]
        original_dir = next(self.outputs.rglob("blocks.json")).parent

        restart = ApiServer(token="test-token", input_roots=[self.inputs],
                            development=True, output_root=self.outputs)
        httpd = restart.make_server(port=0)
        thread = threading.Thread(target=httpd.serve_forever, daemon=True)
        thread.start()
        port = httpd.server_address[1]

        def call(method, path, body=None):
            conn = http.client.HTTPConnection("127.0.0.1", port, timeout=10)
            headers = {"Authorization": "Bearer test-token"}
            payload = None
            if body is not None:
                payload = json.dumps(body).encode("utf-8")
                headers["Content-Type"] = "application/json"
            conn.request(method, path, payload, headers)
            response = conn.getresponse()
            data = response.read()
            status_code = response.status
            conn.close()
            return status_code, json.loads(data.decode("utf-8")) if data else None

        try:
            status, listed = call("GET", "/runs")
            self.assertEqual(status, 200)
            self.assert_contract(listed, "runs_response")
            self.assertEqual(len(listed["runs"]), 1)
            persisted = listed["runs"][0]
            self.assertRegex(persisted["run_id"], r"^run-[0-9a-f]{24}$")
            self.assertNotEqual(persisted["run_id"], original_id)
            self.assertEqual(persisted["lesson"], "lesson.md")
            self.assertEqual(persisted["status"], "succeeded")
            self.assertTrue(persisted["result_available"])
            self.assertNotIn(str(self.outputs), json.dumps(listed))
            self.assertNotIn(str(self.root), json.dumps(listed))
            status, one = call("GET", f"/runs/{persisted['run_id']}")
            self.assertEqual(status, 200)
            self.assert_contract(one, "run_response")
            self.assertEqual(one["run"], persisted)
            status, result = call("GET", f"/runs/{persisted['run_id']}/result")
            self.assertEqual(status, 200)
            self.assert_contract(result, "run_result")
            self.assertEqual(result["blocks"], original_result["blocks"])
            conn = http.client.HTTPConnection("127.0.0.1", port, timeout=10)
            conn.request("GET", f"/runs/{persisted['run_id']}/assets/assets/led-circuit.svg",
                         headers={"Authorization": "Bearer test-token"})
            response = conn.getresponse()
            asset = response.read()
            conn.close()
            self.assertEqual(response.status, 200)
            self.assertIn(b"<svg", asset)

            status, deleted = call("DELETE", f"/runs/{persisted['run_id']}")
            self.assertEqual(status, 200)
            self.assert_contract(deleted, "run_delete_response")
            self.assertEqual(deleted, {"schema_version": 1, "run_id": persisted["run_id"], "deleted": True})
            self.assertFalse(original_dir.exists())
            self.assertTrue(self.outputs.is_dir())
            status, error = call("GET", f"/runs/{persisted['run_id']}")
            self.assertEqual(status, 404)
            self.assert_contract(error, "error")
            status, error = call("GET", f"/runs/{persisted['run_id']}/result")
            self.assertEqual(status, 404)
            self.assert_contract(error, "error")
            status, listed = call("GET", "/runs")
            self.assertEqual(listed["runs"], [])
            status, error = call("DELETE", f"/runs/{persisted['run_id']}")
            self.assertEqual(status, 404)
            self.assert_contract(error, "error")
        finally:
            httpd.shutdown()
            httpd.server_close()
            restart.manager.close()

    def test_history_scan_skips_unsafe_entries_and_rejects_active_delete(self):
        outside = self.root / "outside-run"
        outside.mkdir()
        (outside / "summary.json").write_text(json.dumps({"status": "done"}), encoding="utf-8")
        (self.outputs / "lesson").mkdir(parents=True)
        (self.outputs / "lesson" / "20260101-000000-linked").symlink_to(outside, target_is_directory=True)
        good = self.outputs / "lesson" / "20260101-000001-bad"
        good.mkdir(parents=True)
        (good / "summary.json").write_text("{not json", encoding="utf-8")
        symlink_blocks = self.outputs / "lesson" / "20260101-000002-blocks"
        symlink_blocks.mkdir(parents=True)
        (symlink_blocks / "summary.json").write_text(json.dumps({
            "status": "done", "adapter": "fake", "model": "model-x",
            "warnings": ["secret path /home/someone/file and " + str(self.outputs / "x")],
            "error": "failed at " + str(self.outputs / "y"),
        }), encoding="utf-8")
        (symlink_blocks / "meta.json").write_text(json.dumps({"lesson": "lesson.md",
                                                              "source_path": str(self.root / "lesson.md")}),
                                                  encoding="utf-8")
        (symlink_blocks / "blocks.json").symlink_to(outside / "summary.json")
        status, listed, _ = self.request("GET", "/runs")
        self.assertEqual(status, 200)
        self.assert_contract(listed, "runs_response")
        rows = [row for row in listed["runs"] if row["run_id"].startswith("run-")]
        self.assertEqual(len(rows), 1)
        row = rows[0]
        self.assertEqual(row["status"], "succeeded")
        self.assertFalse(row["result_available"])
        self.assertNotIn(str(self.outputs), json.dumps(row))
        self.assertNotIn("/home/someone", json.dumps(row))
        self.assertIn("[path]", json.dumps(row))
        status, error, _ = self.request("GET", f"/runs/{row['run_id']}/result")
        self.assertEqual(status, 409)
        self.assert_contract(error, "error")
        self.assertTrue(outside.is_dir())
        # The symlinked lesson directory is not discoverable or deletable.
        linked_id = "run-" + __import__("hashlib").sha256(
            b"lesson/20260101-000000-linked").hexdigest()[:24]
        status, error, _ = self.request("DELETE", f"/runs/{linked_id}")
        self.assertEqual(status, 404)
        self.assertTrue(outside.is_dir())
        status, error, _ = self.request("DELETE", f"/runs/{row['run_id']}")
        self.assertEqual(status, 200)
        self.assert_contract(error, "run_delete_response")
        self.assertFalse(symlink_blocks.exists())
        self.assertTrue(outside.is_dir())

        release = threading.Event()
        started = threading.Event()
        self.fake.release = release
        self.fake.started = started
        status, body, _ = self.request("POST", "/runs", body={
            "schema_version": 1, "path": str(self.lesson),
            "adapter": "fake", "model": "model-x", "mode": "full"})
        self.assertEqual(status, 202)
        run_id = body["run"]["run_id"]
        self.assertTrue(started.wait(5))
        status, error, _ = self.request("DELETE", f"/runs/{run_id}")
        self.assertEqual(status, 409)
        self.assert_contract(error, "error")
        self.assertEqual(error["error"]["code"], "run_active")
        release.set()
        self.assertEqual(self.wait_run(run_id)["status"], "succeeded")

        cors = ApiServer(token="test-token", input_roots=[self.inputs],
                         development=True, output_root=self.outputs,
                         allowed_origin="http://127.0.0.1:5173")
        cors_httpd = cors.make_server(port=0)
        cors_thread = threading.Thread(target=cors_httpd.serve_forever, daemon=True)
        cors_thread.start()
        try:
            conn = http.client.HTTPConnection("127.0.0.1", cors_httpd.server_address[1], timeout=10)
            conn.request("OPTIONS", f"/runs/{run_id}", headers={
                "Origin": "http://127.0.0.1:5173",
                "Access-Control-Request-Method": "DELETE",
            })
            response = conn.getresponse()
            response.read()
            conn.close()
            self.assertEqual(response.status, 204)
            self.assertIn("DELETE", response.getheader("Access-Control-Allow-Methods"))
        finally:
            cors_httpd.shutdown()
            cors_httpd.server_close()
            cors.manager.close()

    def test_cancel_mid_run_and_queue_one_at_a_time(self):
        release = threading.Event()
        started = threading.Event()
        self.fake.release = release
        self.fake.started = started
        status, first, _ = self.request("POST", "/runs", body={
            "schema_version": 1, "path": str(self.lesson),
            "adapter": "fake", "model": "model-x", "mode": "full"})
        self.assertEqual(status, 202)
        first_id = first["run"]["run_id"]
        self.assertTrue(started.wait(5))
        status, second, _ = self.request("POST", "/runs", body={
            "schema_version": 1, "path": str(self.lesson),
            "adapter": "fake", "model": "model-x", "mode": "full"})
        self.assertEqual(status, 202)
        second_id = second["run"]["run_id"]
        self.assertEqual(self.wait_run(second_id, terminal=False)["status"], "queued")

        status, cancel_body, _ = self.request("POST", f"/runs/{first_id}/cancel")
        self.assertEqual(status, 202)
        self.assert_contract(cancel_body, "run_response")
        events = self.read_events(first_id)
        self.assertEqual(events[-1]["kind"], "cancelled")
        self.assertEqual(events[-1]["message"], "Run cancelled")
        first_run = self.wait_run(first_id)
        self.assertEqual(first_run["status"], "cancelled")
        status, error, _ = self.request("GET", f"/runs/{first_id}/result")
        self.assertEqual(status, 409)
        self.assert_contract(error, "error")
        release.set()
        second_events = self.read_events(second_id)
        self.assertEqual(second_events[-1]["kind"], "done")
        self.assertEqual(self.wait_run(second_id)["status"], "succeeded")

    def test_shell_path_handoff_requires_shell_token_and_allows_only_registered_path(self):
        outside = self.root / "picked.md"
        outside.write_text("# Picked\nSource text.\n", encoding="utf-8")
        unprovided = self.root / "unprovided.md"
        unprovided.write_text("# Unprovided\nSource text.\n", encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "shell token must differ"):
            ApiServer(token="same", shell_token="same", input_roots=[self.inputs],
                      output_root=self.outputs)
        api = ApiServer(token="viewer-token", input_roots=[self.inputs],
                        output_root=self.outputs, shell_token="shell-secret")
        httpd = api.make_server(port=0)
        thread = threading.Thread(target=httpd.serve_forever, daemon=True)
        thread.start()
        port = httpd.server_address[1]

        def call(method, path, *, token, body=None):
            conn = http.client.HTTPConnection("127.0.0.1", port, timeout=10)
            headers = {}
            if token is not None:
                headers["Authorization"] = f"Bearer {token}"
            payload = None
            if body is not None:
                payload = json.dumps(body).encode("utf-8")
                headers["Content-Type"] = "application/json"
            conn.request(method, path, payload, headers)
            response = conn.getresponse()
            data = response.read()
            status = response.status
            conn.close()
            return status, json.loads(data.decode("utf-8")) if data else None

        try:
            body = {"schema_version": 1, "path": str(outside)}
            status, error = call("POST", "/shell/lesson-path", token="viewer-token", body=body)
            self.assertEqual(status, 401)
            self.assert_contract(error, "error")
            status, error = call("POST", "/runs", token="shell-secret", body={
                "schema_version": 1, "path": str(outside),
                "adapter": "fake", "model": "model-x", "mode": "full"})
            self.assertEqual(status, 401)
            self.assert_contract(error, "error")
            status, error = call("POST", "/shell/lesson-path", token="shell-secret", body={
                "schema_version": 1, "path": str(unprovided), "extra": 1})
            self.assertEqual(status, 400)
            self.assert_contract(error, "error")
            status, registered = call("POST", "/shell/lesson-path", token="shell-secret", body=body)
            self.assertEqual(status, 200)
            self.assert_contract(registered, "shell_path_response")
            self.assertEqual(registered["path"], str(outside.resolve()))
            status, run = call("POST", "/runs", token="viewer-token", body={
                "schema_version": 1, "path": str(outside),
                "adapter": "fake", "model": "model-x", "mode": "full"})
            self.assertEqual(status, 202)
            self.assert_contract(run, "run_response")
            run_id = run["run"]["run_id"]
            deadline = time.time() + 5
            while time.time() < deadline:
                status, state = call("GET", f"/runs/{run_id}", token="viewer-token")
                if state["run"]["status"] in ("succeeded", "failed", "cancelled"):
                    break
                time.sleep(0.01)
            self.assertEqual(state["run"]["status"], "succeeded")
            status, error = call("POST", "/runs", token="viewer-token", body={
                "schema_version": 1, "path": str(unprovided),
                "adapter": "fake", "model": "model-x", "mode": "full"})
            self.assertEqual(status, 403)
            self.assert_contract(error, "error")
            self.assertEqual(error["error"]["code"], "local_paths_disabled")
            status, error = call("POST", "/shell/lesson-path", token="viewer-token", body=body)
            self.assertEqual(status, 401)
            self.assert_contract(error, "error")
        finally:
            httpd.shutdown()
            httpd.server_close()
            api.manager.close()

        disabled = ApiServer(token="viewer-token", input_roots=[self.inputs],
                             output_root=self.outputs)
        httpd = disabled.make_server(port=0)
        thread = threading.Thread(target=httpd.serve_forever, daemon=True)
        thread.start()
        try:
            conn = http.client.HTTPConnection("127.0.0.1", httpd.server_address[1], timeout=10)
            conn.request("POST", "/shell/lesson-path", body=b'{"schema_version":1,"path":"/x.md"}',
                         headers={"Authorization": "Bearer anything", "Content-Type": "application/json"})
            response = conn.getresponse()
            body = json.loads(response.read().decode("utf-8"))
            self.assertEqual(response.status, 404)
            self.assert_contract(body, "error")
            conn.close()
        finally:
            httpd.shutdown()
            httpd.server_close()
            disabled.manager.close()

    def test_development_flag_source_check_cors_and_origin_validation(self):
        with mock.patch("api.server.running_from_source", return_value=False):
            with self.assertRaisesRegex(ValueError, "started from source"):
                ApiServer(token="t", input_roots=[self.inputs], development=True,
                          output_root=self.outputs)
        with self.assertRaisesRegex(ValueError, "never '\\*'"):
            ApiServer(token="t", input_roots=[self.inputs], development=True,
                      allowed_origin="*", output_root=self.outputs)
        api = ApiServer(token="cors-token", input_roots=[self.inputs], development=True,
                        allowed_origin="http://127.0.0.1:4173", output_root=self.outputs)
        httpd = api.make_server(port=0)
        thread = threading.Thread(target=httpd.serve_forever, daemon=True)
        thread.start()
        port = httpd.server_address[1]
        try:
            conn = http.client.HTTPConnection("127.0.0.1", port, timeout=10)
            conn.request("GET", "/health", headers={
                "Authorization": "Bearer cors-token", "Origin": "http://127.0.0.1:4173"})
            response = conn.getresponse()
            response.read()
            self.assertEqual(response.status, 200)
            self.assertEqual(response.getheader("Access-Control-Allow-Origin"),
                             "http://127.0.0.1:4173")
            conn.close()
        finally:
            httpd.shutdown()
            httpd.server_close()
            api.manager.close()

    def test_packaged_sidecar_output_root_and_source_gate(self):
        self.assertEqual(pipeline_run.default_output_root(), pipeline_run.ROOT / "out")
        with mock.patch.dict(os.environ, {"STUDYFORGE_OUTPUT_ROOT": str(self.root / "override")}):
            self.assertEqual(pipeline_run.default_output_root(), self.root / "override")
        with mock.patch.object(sys, "frozen", True, create=True), \
                mock.patch.dict(os.environ, {"XDG_DATA_HOME": str(self.root / "xdg"), "STUDYFORGE_OUTPUT_ROOT": ""}):
            self.assertEqual(pipeline_run.default_output_root(), self.root / "xdg" / "studyforge" / "out")
        with mock.patch.object(sys, "frozen", True, create=True), \
                mock.patch.dict(os.environ, {"HOME": str(self.root / "home"), "STUDYFORGE_OUTPUT_ROOT": ""}):
            os.environ.pop("XDG_DATA_HOME", None)
            self.assertEqual(pipeline_run.default_output_root(),
                             self.root / "home" / ".local" / "share" / "studyforge" / "out")
        with mock.patch.object(sys, "frozen", True, create=True):
            self.assertFalse(api_server.running_from_source())
        with mock.patch.dict(os.environ, {"STUDYFORGE_PACKAGED": "1"}):
            self.assertFalse(api_server.running_from_source())

    def test_cli_help_entry_point(self):
        result = subprocess.run([sys.executable, "-m", "api", "--help"],
                                cwd=ROOT, capture_output=True, text=True, timeout=15)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("Run the StudyForge local API", result.stdout)
        self.assertIn("--development", result.stdout)

    def test_cors_preflight_exact_origin_without_token(self):
        api = ApiServer(token="cors-token", input_roots=[self.inputs], development=True,
                        allowed_origin="http://127.0.0.1:4173", output_root=self.outputs)
        httpd = api.make_server(port=0)
        thread = threading.Thread(target=httpd.serve_forever, daemon=True)
        thread.start()
        port = httpd.server_address[1]
        try:
            conn = http.client.HTTPConnection("127.0.0.1", port, timeout=10)
            conn.request("OPTIONS", "/runs", headers={
                "Origin": "http://127.0.0.1:4173",
                "Access-Control-Request-Method": "POST",
            })
            response = conn.getresponse()
            response.read()
            self.assertEqual(response.status, 204)
            self.assertEqual(response.getheader("Access-Control-Allow-Origin"),
                             "http://127.0.0.1:4173")
            self.assertNotEqual(response.getheader("Access-Control-Allow-Origin"), "*")
            conn.close()
            conn = http.client.HTTPConnection("127.0.0.1", port, timeout=10)
            conn.request("OPTIONS", "/runs", headers={
                "Origin": "http://evil.example",
                "Access-Control-Request-Method": "POST",
            })
            response = conn.getresponse()
            body = json.loads(response.read().decode("utf-8"))
            self.assertEqual(response.status, 401)
            self.assert_contract(body, "error")
            self.assertIsNone(response.getheader("Access-Control-Allow-Origin"))
            conn.close()
        finally:
            httpd.shutdown()
            httpd.server_close()
            api.manager.close()

    def test_folder_paths_are_rejected(self):
        folder = self.inputs / "folder"
        folder.mkdir()
        (folder / "a.md").write_text("# A\n", encoding="utf-8")
        status, body, _ = self.request("POST", "/runs", body={
            "schema_version": 1, "path": str(folder),
            "adapter": "fake", "model": "model-x", "mode": "full"})
        self.assertEqual(status, 400)
        self.assert_contract(body, "error")
        self.assertEqual(body["error"]["code"], "invalid_path")
        self.assertEqual(self.api.manager.runs(), [])

    def test_non_ascii_auth_and_unknown_method_keep_contract(self):
        status, body, _ = self.request("GET", "/health", token="tok\u00e9")
        self.assertEqual(status, 401)
        self.assert_contract(body, "error")
        status, body, _ = self.request("TRACE", "/health", token=None)
        self.assertEqual(status, 401)
        self.assert_contract(body, "error")
        status, body, _ = self.request("TRACE", "/health")
        self.assertEqual(status, 405)
        self.assert_contract(body, "error")

    def test_error_messages_sanitize_arbitrary_local_paths(self):
        self.fake.fail_message = "boom at /tmp/secretpath/file\nsee /home/user/My Lessons/lesson.md"
        status, body, _ = self.request("POST", "/runs", body={
            "schema_version": 1, "path": str(self.lesson),
            "adapter": "fake", "model": "model-x", "mode": "full"})
        self.assertEqual(status, 202)
        run_id = body["run"]["run_id"]
        events = self.read_events(run_id)
        self.assertEqual(events[-1]["kind"], "error")
        self.assertIn("[path]", events[-1]["message"])
        self.assertNotIn("/tmp/secretpath/file", json.dumps(events))
        self.assertNotIn("My Lessons", json.dumps(events))
        run = self.wait_run(run_id)
        self.assertEqual(run["status"], "failed")
        self.assertIn("[path]", run["error"])
        self.assertNotIn("/tmp/secretpath/file", json.dumps(run))
        self.assertNotIn("My Lessons", json.dumps(run))
        status, error, _ = self.request("GET", f"/runs/{run_id}/result")
        self.assertEqual(status, 409)
        self.assert_contract(error, "error")

    def test_completed_with_errors_result_and_retry_failed_parts_endpoint(self):
        self.fake.response = make_response("<<<BLOCKS\n{not json}\nBLOCKS>>>")
        status, body, _ = self.request("POST", "/runs", body={
            "schema_version": 1, "path": str(self.lesson),
            "adapter": "fake", "model": "model-x", "mode": "full"})
        self.assertEqual(status, 202)
        run_id = body["run"]["run_id"]
        events = self.read_events(run_id)
        self.assertEqual(events[-1]["kind"], "done")
        self.assertEqual(len(events[-1]["failed_parts"]), 1)
        failed = events[-1]["failed_parts"][0]
        self.assertIn("parse error", failed["cause"])
        self.assertEqual(len(self.fake.calls), 2)  # one retry only
        run = self.wait_run(run_id)
        self.assertEqual(run["status"], "succeeded_with_errors")
        self.assertTrue(run["result_available"])
        status, result, _ = self.request("GET", f"/runs/{run_id}/result")
        self.assertEqual(status, 200)
        self.assert_contract(result, "run_result")
        self.assert_contract(result["blocks"], "blocks.v2.schema.json")
        self.assertEqual(len(result["failed_parts"]), 1)
        self.assertEqual(result["failed_parts"][0]["block_id"], "b2")
        self.assertEqual(result["blocks"]["blocks"][0]["type"], "heading")
        self.assertEqual(result["blocks"]["blocks"][1]["type"], "note")
        self.assertEqual(result["blocks"]["blocks"][1]["id"], result["failed_parts"][0]["block_id"])
        status, result, _ = self.request("GET", f"/runs/{run_id}/result")
        self.assertEqual(result["failed_parts"][0]["heading"], "Lesson")

        self.fake.response = make_response(simple_raw)
        status, retry_body, _ = self.request("POST", f"/runs/{run_id}/retry-failed-parts")
        self.assertEqual(status, 202)
        self.assert_contract(retry_body, "run_response")
        retry_id = retry_body["run"]["run_id"]
        self.assertNotEqual(retry_id, run_id)
        retry_events = self.read_events(retry_id)
        self.assertEqual(retry_events[-1]["kind"], "done")
        retry_run = self.wait_run(retry_id)
        self.assertEqual(retry_run["status"], "succeeded")
        self.assertEqual(len(self.fake.calls), 3)  # only the failed part was requested again
        status, retry_result, _ = self.request("GET", f"/runs/{retry_id}/result")
        self.assertEqual(status, 200)
        self.assert_contract(retry_result, "run_result")
        self.assertEqual(retry_result["failed_parts"], [])
        self.assertEqual(retry_result["blocks"]["blocks"][0]["type"], "theory")
        retry_summaries = [json.loads(path.read_text(encoding="utf-8"))
                           for path in self.outputs.rglob("summary.json")]
        retry_summary = next(summary for summary in retry_summaries if summary.get("retried_from"))
        self.assertEqual(retry_summary["pipeline_requests"], 1)

        # A successful run has nothing to retry.
        status, error, _ = self.request("POST", f"/runs/{retry_id}/retry-failed-parts")
        self.assertEqual(status, 409)
        self.assert_contract(error, "error")
        self.assertEqual(error["error"]["code"], "retry_unavailable")

    def test_persisted_completed_with_errors_result_and_retry_after_restart(self):
        self.fake.response = make_response("<<<BLOCKS\n{not json}\nBLOCKS>>>")
        status, body, _ = self.request("POST", "/runs", body={
            "schema_version": 1, "path": str(self.lesson),
            "adapter": "fake", "model": "model-x", "mode": "full"})
        self.assertEqual(status, 202)
        self.assertEqual(self.wait_run(body["run"]["run_id"])["status"], "succeeded_with_errors")
        original_id = body["run"]["run_id"]
        self.assertEqual(len(self.fake.calls), 2)

        self.fake.response = make_response('<<<BLOCKS\n{"blocks":[{"id":"b","type":"theory","provenance":"source","text":"Source text."}]}\nBLOCKS>>>')
        restart = ApiServer(token="test-token", input_roots=[self.inputs],
                            development=True, output_root=self.outputs)
        httpd = restart.make_server(port=0)
        thread = threading.Thread(target=httpd.serve_forever, daemon=True)
        thread.start()
        port = httpd.server_address[1]

        def call(method, path):
            conn = http.client.HTTPConnection("127.0.0.1", port, timeout=10)
            conn.request(method, path, None, {"Authorization": "Bearer test-token"})
            response = conn.getresponse()
            data = response.read()
            status_code = response.status
            conn.close()
            return status_code, json.loads(data.decode("utf-8")) if data else None

        try:
            status, listed = call("GET", "/runs")
            self.assertEqual(status, 200)
            persisted = listed["runs"][0]
            self.assertEqual(persisted["status"], "succeeded_with_errors")
            self.assertTrue(persisted["result_available"])
            status, result = call("GET", f"/runs/{persisted['run_id']}/result")
            self.assertEqual(status, 200)
            self.assert_contract(result, "run_result")
            self.assertEqual(result["failed_parts"][0]["block_id"], "b2")
            conn = http.client.HTTPConnection("127.0.0.1", port, timeout=10)
            conn.request("POST", f"/runs/{persisted['run_id']}/retry-failed-parts",
                         headers={"Authorization": "Bearer test-token"})
            response = conn.getresponse()
            retry_body = json.loads(response.read().decode("utf-8"))
            conn.close()
            self.assertEqual(response.status, 202)
            self.assert_contract(retry_body, "run_response")
            retry_id = retry_body["run"]["run_id"]
            deadline = time.time() + 5
            state = None
            while time.time() < deadline:
                status, state = call("GET", f"/runs/{retry_id}")
                if state["run"]["status"] in ("succeeded", "succeeded_with_errors", "failed", "cancelled"):
                    break
                time.sleep(0.01)
            self.assertEqual(state["run"]["status"], "succeeded")
            self.assertEqual(len(self.fake.calls), 3)
            status, retry_result = call("GET", f"/runs/{retry_id}/result")
            self.assertEqual(status, 200)
            self.assertEqual(retry_result["blocks"]["blocks"][0]["id"], "b1")
            self.assertEqual(retry_result["failed_parts"], [])
        finally:
            httpd.shutdown()
            httpd.server_close()
            restart.manager.close()
        self.assertTrue(original_id.startswith("run-"))

    def test_summary_default_mode_other_mode_endpoint_and_parallel_override(self):
        summary_raw = (
            '<<<BLOCKS\n{"schema_version":2,"blocks":['
            '{"id":"h","type":"heading","provenance":"ai-generated","title":"Tóm tắt","level":1},'
            '{"id":"t","type":"theory","provenance":"ai-generated","text":"Source text."}]}\nBLOCKS>>>'
        )
        self.fake.response = make_response(summary_raw)
        seen = {}
        real_main = pipeline_run.main

        def capture(*args, **kwargs):
            seen.update(kwargs)
            return real_main(*args, **kwargs)

        with mock.patch("api.runs.pipeline_run.main", side_effect=capture):
            status, body, _ = self.request("POST", "/runs", body={
                "schema_version": 1, "path": str(self.lesson),
                "adapter": "fake", "model": "model-x"})
            self.assertEqual(status, 202)
            self.assert_contract(body, "run_response")
            self.assertEqual(body["run"]["mode"], "summary")
            run_id = body["run"]["run_id"]
            run = self.wait_run(run_id)
            self.assertEqual(run["status"], "succeeded")
            self.assertEqual(run["mode"], "summary")
            self.assertEqual(seen["mode"], "summary")
            status, result, _ = self.request("GET", f"/runs/{run_id}/result")
            self.assertEqual(status, 200)
            self.assert_contract(result, "run_result")
            self.assertEqual(result["mode"], "summary")

            self.fake.response = make_response(simple_raw)
            status, body, _ = self.request("POST", f"/runs/{run_id}/generate-other", body={
                "schema_version": 1, "mode": "full"})
            self.assertEqual(status, 202)
            self.assert_contract(body, "run_response")
            self.assertEqual(body["run"]["mode"], "full")
            full_id = body["run"]["run_id"]
            full_run = self.wait_run(full_id)
            self.assertEqual(full_run["status"], "succeeded")
            self.assertEqual(full_run["mode"], "full")
            self.assertEqual(seen["mode"], "full")
            status, full_result, _ = self.request("GET", f"/runs/{full_id}/result")
            self.assertEqual(full_result["mode"], "full")

            self.fake.response = make_response(simple_raw)
            status, body, _ = self.request("POST", "/runs", body={
                "schema_version": 1, "path": str(self.lesson),
                "adapter": "fake", "model": "model-x", "mode": "full", "parallel_parts": 1})
            self.assertEqual(status, 202)
            self.wait_run(body["run"]["run_id"])
            self.assertEqual(seen["mode"], "full")
            self.assertEqual(seen["max_parallel"], 1)

        status, error, _ = self.request("POST", "/runs", body={
            "schema_version": 1, "path": str(self.lesson),
            "adapter": "fake", "model": "model-x", "mode": "bogus"})
        self.assertEqual(status, 400)
        self.assert_contract(error, "error")
        status, error, _ = self.request("POST", "/runs", body={
            "schema_version": 1, "path": str(self.lesson),
            "adapter": "fake", "model": "model-x", "parallel_parts": 3})
        self.assertEqual(status, 400)
        self.assert_contract(error, "error")
        status, error, _ = self.request("POST", f"/runs/{run_id}/generate-other", body={
            "schema_version": 1, "mode": "nope"})
        self.assertEqual(status, 400)
        self.assert_contract(error, "error")

    def test_generate_other_unavailable_for_failed_run(self):
        status, body, _ = self.request("POST", "/runs", body={
            "schema_version": 1, "path": str(self.lesson),
            "adapter": "fake", "model": "model-x", "mode": "full"})
        # First run succeeds; a failed run has no validated result to switch.
        self.wait_run(body["run"]["run_id"])
        self.fake.fail_message = "provider exploded"
        status, body, _ = self.request("POST", "/runs", body={
            "schema_version": 1, "path": str(self.lesson),
            "adapter": "fake", "model": "model-x", "mode": "full"})
        failed_id = body["run"]["run_id"]
        self.assertEqual(self.wait_run(failed_id)["status"], "failed")
        status, error, _ = self.request("POST", f"/runs/{failed_id}/generate-other", body={
            "schema_version": 1, "mode": "summary"})
        self.assertEqual(status, 409)
        self.assert_contract(error, "error")
        self.assertEqual(error["error"]["code"], "mode_unavailable")
        self.fake.fail_message = None
        status, error, _ = self.request("POST", "/runs/run-0123456789abcdef/generate-other", body={
            "schema_version": 1, "mode": "summary"})
        self.assertEqual(status, 404)

    def test_persisted_run_reuses_recorded_parallel_parts_for_other_mode(self):
        # The parallel choice is part of the run record (AGENTS.md): after an app
        # restart, generate-other must reuse the recorded 1|2, not the config default.
        self.fake.response = make_response(simple_raw)
        seen = {}
        real_main = pipeline_run.main

        def capture(*args, **kwargs):
            seen.update(kwargs)
            return real_main(*args, **kwargs)

        with mock.patch("api.runs.pipeline_run.main", side_effect=capture):
            status, body, _ = self.request("POST", "/runs", body={
                "schema_version": 1, "path": str(self.lesson),
                "adapter": "fake", "model": "model-x", "mode": "full", "parallel_parts": 1})
            self.assertEqual(status, 202)
            run_id = body["run"]["run_id"]
            self.assertEqual(self.wait_run(run_id)["status"], "succeeded")
            self.assertEqual(seen["max_parallel"], 1)
            run_dir = next(self.outputs.rglob("blocks.json")).parent
            meta = json.loads((run_dir / "meta.json").read_text(encoding="utf-8"))
            self.assertEqual(meta["parallel_parts"], 1)

        restart = ApiServer(token="test-token", input_roots=[self.inputs],
                            development=True, output_root=self.outputs)
        httpd = restart.make_server(port=0)
        thread = threading.Thread(target=httpd.serve_forever, daemon=True)
        thread.start()
        port = httpd.server_address[1]

        def call(method, path, payload=None):
            conn = http.client.HTTPConnection("127.0.0.1", port, timeout=10)
            headers = {"Authorization": "Bearer test-token"}
            if payload is not None:
                headers["Content-Type"] = "application/json"
            conn.request(method, path, json.dumps(payload).encode() if payload else None, headers)
            response = conn.getresponse()
            data = response.read()
            status_code = response.status
            conn.close()
            return status_code, json.loads(data.decode("utf-8")) if data else None

        try:
            status, listed = call("GET", "/runs")
            self.assertEqual(status, 200)
            persisted_id = listed["runs"][0]["run_id"]
            with mock.patch("api.runs.pipeline_run.main", side_effect=capture):
                self.fake.response = make_response(simple_raw)
                status, body = call("POST", f"/runs/{persisted_id}/generate-other",
                                    {"schema_version": 1, "mode": "summary"})
                self.assertEqual(status, 202)
                self.assertEqual(seen["mode"], "summary")
                self.assertEqual(seen["max_parallel"], 1)
        finally:
            httpd.shutdown()
            httpd.server_close()

    def test_summary_failed_retry_preserves_summary_mode(self):
        summary_raw = (
            '<<<BLOCKS\n{"schema_version":2,"blocks":['
            '{"id":"h","type":"heading","provenance":"ai-generated","title":"Tóm tắt","level":1},'
            '{"id":"t","type":"theory","provenance":"ai-generated","text":"Source text."}]}\nBLOCKS>>>'
        )
        self.fake.response = make_response("<<<BLOCKS\n{not json}\nBLOCKS>>>")
        status, body, _ = self.request("POST", "/runs", body={
            "schema_version": 1, "path": str(self.lesson),
            "adapter": "fake", "model": "model-x"})
        self.assertEqual(status, 202)
        original_id = body["run"]["run_id"]
        self.assertEqual(self.wait_run(original_id)["status"], "succeeded_with_errors")
        self.assertEqual(len(self.fake.calls), 2)
        self.fake.response = make_response(summary_raw)
        status, retry, _ = self.request("POST", f"/runs/{original_id}/retry-failed-parts")
        self.assertEqual(status, 202)
        self.assert_contract(retry, "run_response")
        self.assertEqual(retry["run"]["mode"], "summary")
        retry_id = retry["run"]["run_id"]
        self.assertEqual(self.wait_run(retry_id)["status"], "succeeded")
        self.assertEqual(len(self.fake.calls), 3)
        status, result, _ = self.request("GET", f"/runs/{retry_id}/result")
        self.assertEqual(result["mode"], "summary")

    def test_unknown_run_and_unknown_endpoint_return_error_contracts(self):
        run_id = "run-0123456789abcdef"
        for method, path, expected in (
            ("GET", f"/runs/{run_id}", 404),
            ("POST", f"/runs/{run_id}/cancel", 404),
            ("GET", f"/runs/{run_id}/result", 404),
            ("GET", f"/runs/{run_id}/events", 404),
            ("GET", "/missing", 404),
        ):
            with self.subTest(path=path):
                status, body, _ = self.request(method, path)
                self.assertEqual(status, expected)
                self.assert_contract(body, "error")


if __name__ == "__main__":
    unittest.main()
