"""Smoke-test the frozen sidecar through the real API with a fake OpenCode CLI.

Offline: the fake CLI returns the recorded vi-gpio response and never contacts
a provider. Used locally after `npm run build:sidecar` and in CI builds.
"""
import json
import os
import shutil
import stat
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
FIXTURE = REPO_ROOT / "tests" / "fixtures" / "vi_gpio_v15_live" / "attempt0.raw.txt"
LESSON = REPO_ROOT / "samples" / "vi-gpio" / "lesson.md"


def request(url, token, *, method="GET", body=None):
    data = None if body is None else json.dumps(body).encode("utf-8")
    req = urllib.request.Request(url, data=data, method=method)
    req.add_header("Authorization", f"Bearer {token}")
    if data is not None:
        req.add_header("Content-Type", "application/json")
    with urllib.request.urlopen(req, timeout=20) as response:
        payload = response.read()
        if response.headers.get_content_type() == "application/json":
            return response.status, json.loads(payload), response.headers
        return response.status, payload, response.headers


def main():
    if len(sys.argv) != 2:
        print("usage: smoke_sidecar.py <studyforge-api-binary>", file=sys.stderr)
        return 2
    binary = Path(sys.argv[1]).resolve()
    if not binary.is_file() or not os.access(binary, os.X_OK):
        print(f"missing executable sidecar: {binary}", file=sys.stderr)
        return 2
    help_result = subprocess.run([binary, "--help"], capture_output=True, text=True, timeout=30)
    if help_result.returncode != 0 or "--development" not in help_result.stdout:
        print(f"sidecar --help failed: {help_result.returncode} {help_result.stdout} {help_result.stderr}", file=sys.stderr)
        return 1
    try:
        guard = subprocess.run(
            [binary, "--token", "should-not-start"],
            capture_output=True,
            text=True,
            timeout=10,
            env={**os.environ, "STUDYFORGE_TEST_ADAPTER": "recorded_adapter"},
        )
    except subprocess.TimeoutExpired:
        print("packaged sidecar did not reject STUDYFORGE_TEST_ADAPTER", file=sys.stderr)
        return 1
    if guard.returncode == 0 or "only allowed when started from source" not in (guard.stderr + guard.stdout):
        print("packaged sidecar did not reject STUDYFORGE_TEST_ADAPTER", file=sys.stderr)
        return 1

    with tempfile.TemporaryDirectory(prefix="studyforge-sidecar-smoke-") as raw_temp:
        temp = Path(raw_temp)
        home = temp / "home"
        bin_dir = temp / "bin"
        data_home = temp / "data"
        output_root = data_home / "studyforge" / "out"
        home.mkdir()
        bin_dir.mkdir()
        (home / ".cache" / "opencode").mkdir(parents=True)
        (home / ".cache" / "opencode" / "models.json").write_text(
            json.dumps({
                "opencode-go": {
                    "models": {
                        "deepseek-v4.1-flash": {"limit": {"context": 100000}},
                    }
                }
            }),
            encoding="utf-8",
        )
        response_file = temp / "response.json"
        response_file.write_text(
            json.dumps({
                "type": "text",
                "sessionID": "ses_packaged_smoke",
                "part": {"type": "text", "text": FIXTURE.read_text(encoding="utf-8")},
            }),
            encoding="utf-8",
        )
        fake = bin_dir / "opencode"
        fake.write_text(
            "#!/bin/sh\n"
            "if [ \"$1\" = \"--version\" ]; then echo 'opencode 9.9.9'; exit 0; fi\n"
            "if [ \"$1\" = \"auth\" ]; then echo 'credential stored'; exit 0; fi\n"
            "if [ \"$1\" = \"--standalone\" ] && [ \"$2\" = \"models\" ]; then echo 'opencode-go/deepseek-v4.1-flash'; exit 0; fi\n"
            "if [ \"$1\" = \"--standalone\" ]; then cat >/dev/null; cat \"$FAKE_OPENCODE_RESPONSE\"; exit 0; fi\n"
            "exit 2\n",
            encoding="utf-8",
        )
        fake.chmod(fake.stat().st_mode | stat.S_IXUSR)
        env = {
            **os.environ,
            "HOME": str(home),
            "PATH": f"{bin_dir}:/usr/bin:/bin",
            "XDG_DATA_HOME": str(data_home),
            "STUDYFORGE_SHELL_TOKEN": "shell-token-smoke",
            "FAKE_OPENCODE_RESPONSE": str(response_file),
        }
        viewer_token = "viewer-token-smoke"
        proc = subprocess.Popen(
            [
                str(binary),
                "--port", "0",
                "--token", viewer_token,
                "--allowed-origin", "tauri://localhost",
                "--output-root", str(output_root),
            ],
            cwd=temp,
            env=env,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
        )
        try:
            line = proc.stdout.readline().strip()
            if not line:
                raise AssertionError(f"sidecar printed no startup line: {proc.stderr.read()[:500]}")
            info = json.loads(line)
            url = info["url"]
            assert info["token"] == viewer_token
            status, adapters, _ = request(f"{url}/adapters", viewer_token)
            assert status == 200 and adapters["adapters"][0]["installed"] is True
            assert adapters["adapters"][0]["logged_in"] is True
            assert adapters["adapters"][0]["models"] == ["opencode-go/deepseek-v4.1-flash"]
            status, registered, _ = request(
                f"{url}/shell/lesson-path",
                "shell-token-smoke",
                method="POST",
                body={"schema_version": 1, "path": str(LESSON)},
            )
            assert status == 200 and Path(registered["path"]) == LESSON.resolve()
            status, started, _ = request(
                f"{url}/runs",
                viewer_token,
                method="POST",
                body={
                    "schema_version": 1,
                    "path": str(LESSON),
                    "adapter": "opencode",
                    "model": "opencode-go/deepseek-v4.1-flash",
                    "mode": "full",
                },
            )
            assert status == 202
            run_id = started["run"]["run_id"]
            deadline = time.time() + 30
            run = started["run"]
            while time.time() < deadline:
                _, payload, _ = request(f"{url}/runs/{run_id}", viewer_token)
                run = payload["run"]
                if run["status"] in ("succeeded", "failed", "cancelled"):
                    break
                time.sleep(0.1)
            assert run["status"] == "succeeded", run
            _, result, _ = request(f"{url}/runs/{run_id}/result", viewer_token)
            assert result["blocks"]["schema_version"] == 2
            assert len(result["blocks"]["blocks"]) >= 10
            assert result["blocks"]["scenes"][0]["kind"] == "scene"
            # Blocks are written under out/<lesson-dir>/<timestamp>/blocks.json.
            written = list(output_root.glob("vi-gpio/*/blocks.json"))
            assert written, f"no blocks.json under {output_root}"
            diagram = next(
                block for block in result["blocks"]["blocks"]
                if block["type"] == "diagram" and block.get("kind") == "embedded"
            )
            status, asset, headers = request(
                f"{url}/runs/{run_id}/assets/{diagram['asset_path']}", viewer_token)
            assert status == 200 and asset.lstrip().startswith(b"<svg")
            assert "svg" in headers.get_content_type()
            print(json.dumps({
                "sidecar": str(binary),
                "blocks": len(result["blocks"]["blocks"]),
                "scenes": len(result["blocks"]["scenes"]),
                "asset_bytes": len(asset),
                "output": str(written[0]),
            }))
        finally:
            proc.terminate()
            try:
                proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait(timeout=5)
        assert proc.poll() is not None
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
