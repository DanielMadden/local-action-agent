#!/usr/bin/env python3
"""Run the full local-model -> policy -> Screen Agent -> Chrome fixture loop."""

from __future__ import annotations

import argparse
import importlib.util
import json
import os
import shutil
import signal
import socket
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCREEN_ROOT = Path("/Users/danielmadden/Documents/Programming/tools/screen-agent")
SCREEN_HARNESS = SCREEN_ROOT / "scripts/verify_dom_fixture.py"
CHROME_APP_NAME = "Google Chrome for Testing.app"


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Verify the local-model browser loop through the CLI or OpenClaw plugin."
    )
    parser.add_argument(
        "--runner",
        choices=("direct", "openclaw-plugin"),
        default="direct",
    )
    return parser.parse_args()


def load_screen_harness():
    spec = importlib.util.spec_from_file_location("screen_fixture_harness", SCREEN_HARNESS)
    if spec is None or spec.loader is None:
        raise RuntimeError("Could not load Screen Agent fixture harness")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def available_port() -> int:
    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        return int(listener.getsockname()[1])


def find_test_chrome() -> Path:
    override = os.environ.get("SCREEN_AGENT_TEST_CHROME")
    if override:
        return Path(override).expanduser()
    cache = Path.home() / "Library/Caches/ms-playwright"
    candidates = sorted(
        cache.glob(f"chromium-*/chrome-mac-arm64/{CHROME_APP_NAME}/Contents/MacOS/Google Chrome for Testing")
    )
    return candidates[-1] if candidates else Path("/missing/chrome-for-testing")


def fixture_target(debug_port: int) -> dict:
    targets = json.loads(urllib.request.urlopen(f"http://127.0.0.1:{debug_port}/json/list").read())
    for target in targets:
        if target.get("type") == "page" and "safe-agent-fixture.html" in target.get("url", ""):
            return target
    raise RuntimeError("Safe agent fixture was not found in Chrome")


def main() -> int:
    args = parse_args()
    chrome_binary = find_test_chrome()
    if not chrome_binary.exists():
        print(
            "Chrome for Testing was not found in the Playwright cache; "
            "set SCREEN_AGENT_TEST_CHROME to its executable path",
            file=sys.stderr,
        )
        return 2
    harness = load_screen_harness()
    bridge_port = available_port()
    fixture_port = available_port()
    debug_port = available_port()
    runtime_dir = Path(tempfile.mkdtemp(prefix="local-action-agent-e2e-"))
    profile_dir = runtime_dir / "chrome-profile"
    extension_dir = runtime_dir / "screen-agent-extension"
    shutil.copytree(SCREEN_ROOT / "extension/chrome-extension", extension_dir)
    worker_path = extension_dir / "service_worker.js"
    worker_path.write_text(
        worker_path.read_text(encoding="utf-8").replace(
            'const BRIDGE_ORIGIN = "http://127.0.0.1:8765";',
            f'const BRIDGE_ORIGIN = "http://127.0.0.1:{bridge_port}";',
            1,
        ),
        encoding="utf-8",
    )
    policy_path = runtime_dir / "policy.toml"
    policy_path.write_text(
        f'''version = 1

[runtime]
max_steps = 8
max_repeated_actions = 2
default_mode = "dry-run"

[models]
planner = "qwen3-coder:30b"
ollama_url = "http://127.0.0.1:11434"
timeout_seconds = 180

[screen_agent]
command = "{SCREEN_ROOT}/.venv/bin/screen-agent"
backend = "dom"
allow_cursor_fallback = false

[authority]
allowed_actions = ["click", "type", "select", "scroll", "press", "navigate", "submit"]
denied_actions = ["upload", "download", "send", "delete", "purchase", "shell"]
confirmation_required_actions = ["submit"]
allowed_domains = ["127.0.0.1"]
denied_domains = []
allow_subdomains = false
''',
        encoding="utf-8",
    )
    env = {
        **os.environ,
        "SCREEN_AGENT_DOM_STATE_PATH": str(runtime_dir / "dom/latest.json"),
        "SCREEN_AGENT_DOM_REGISTRY_PATH": str(runtime_dir / "dom/tabs.json"),
        "SCREEN_AGENT_TRACE_PATH": str(runtime_dir / "traces.jsonl"),
    }
    processes: list[subprocess.Popen] = []
    try:
        bridge = subprocess.Popen(
            [
                str(SCREEN_ROOT / ".venv/bin/screen-agent"),
                "bridge",
                "serve-dom",
                "--port",
                str(bridge_port),
                "--allow-unsafe-test-clients",
            ],
            cwd=SCREEN_ROOT,
            env=env,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
        )
        processes.append(bridge)
        fixture_server = subprocess.Popen(
            [sys.executable, "-m", "http.server", str(fixture_port), "--bind", "127.0.0.1"],
            cwd=SCREEN_ROOT / "fixtures",
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
        )
        processes.append(fixture_server)
        fixture_url = f"http://127.0.0.1:{fixture_port}/safe-agent-fixture.html"
        chrome = subprocess.Popen(
            [
                str(chrome_binary),
                f"--user-data-dir={profile_dir}",
                f"--remote-debugging-port={debug_port}",
                f"--load-extension={extension_dir}",
                f"--disable-extensions-except={extension_dir}",
                "--use-mock-keychain",
                "--no-first-run",
                "--no-default-browser-check",
                "--new-window",
                fixture_url,
            ],
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
        )
        processes.append(chrome)
        harness.wait_for_url(f"http://127.0.0.1:{bridge_port}/health")
        harness.wait_for_url(fixture_url)
        harness.wait_for_url(f"http://127.0.0.1:{debug_port}/json/version")
        if bridge.poll() is not None:
            raise RuntimeError(f"Screen Agent bridge exited early: {bridge.stdout.read()}")

        target = fixture_target(debug_port)
        cdp = harness.CdpClient(target["webSocketDebuggerUrl"])
        try:
            cdp.call("Runtime.enable")
            for _ in range(50):
                ready = harness.cdp_value(
                    cdp.call(
                        "Runtime.evaluate",
                        {
                            "expression": "({href: location.href, ready: document.readyState})",
                            "returnByValue": True,
                        },
                    )
                )
                if (
                    ready
                    and "safe-agent-fixture.html" in ready.get("href", "")
                    and ready.get("ready") == "complete"
                ):
                    break
                time.sleep(0.1)
            else:
                raise RuntimeError("Fixture page did not finish loading")
        finally:
            cdp.close()

        deadline = time.time() + 10
        last_inspect = ""
        while time.time() < deadline:
            inspect = subprocess.run(
                [
                    str(SCREEN_ROOT / ".venv/bin/screen-agent"),
                    "inspect",
                    "--backend",
                    "dom",
                    "--target-url",
                    fixture_url,
                ],
                check=False,
                cwd=SCREEN_ROOT,
                env=env,
                text=True,
                capture_output=True,
                timeout=10,
            )
            last_inspect = inspect.stdout + inspect.stderr
            if inspect.returncode == 0 and '"candidate_count": 3' in inspect.stdout:
                break
            time.sleep(0.2)
        else:
            registry_path = runtime_dir / "dom/tabs.json"
            registry = (
                registry_path.read_text(encoding="utf-8") if registry_path.exists() else "missing"
            )
            health = (
                urllib.request.urlopen(f"http://127.0.0.1:{bridge_port}/health").read().decode()
            )
            raise RuntimeError(
                "Fixture DOM did not reach Screen Agent:\n"
                f"{last_inspect}\nhealth={health}\nregistry={registry}"
            )

        task = (
            "Complete exactly these four actions, once each and in order: (1) type Ada in "
            "Customer name; (2) select Pro in Plan; (3) scroll down 600 pixels; (4) submit "
            "the Test Form. The runtime record proves which numbered actions already succeeded, "
            "so move to the next one without repeating it. When Workflow Complete is visible, "
            "report complete without clicking it."
        )
        if args.runner == "openclaw-plugin":
            plugin_root = ROOT / "integrations/openclaw-local-action"
            command = [
                str(plugin_root / "node_modules/node/bin/node"),
                str(plugin_root / "scripts/invoke-runtime.mjs"),
            ]
            input_text = json.dumps(
                {
                    "params": {
                        "task": task,
                        "targetUrl": fixture_url,
                        "mode": "execute",
                        "approveConsequential": True,
                    },
                    "config": {
                        "commandPath": str(ROOT / ".venv/bin/local-action-agent"),
                        "policyPath": str(policy_path),
                        "workingDirectory": str(ROOT),
                        "screenAgentDomStatePath": env["SCREEN_AGENT_DOM_STATE_PATH"],
                        "screenAgentDomRegistryPath": env["SCREEN_AGENT_DOM_REGISTRY_PATH"],
                        "allowExecution": True,
                        "allowConsequential": True,
                        "timeoutSeconds": 300,
                    },
                }
            )
        else:
            command = [
                str(ROOT / ".venv/bin/local-action-agent"),
                "--policy",
                str(policy_path),
                "run",
                task,
                "--target-url",
                fixture_url,
                "--execute",
                "--approve-consequential",
            ]
            input_text = None
        result = subprocess.run(
            command,
            check=False,
            cwd=ROOT,
            env=env,
            text=True,
            input=input_text,
            capture_output=True,
            timeout=330,
        )

        cdp = harness.CdpClient(fixture_target(debug_port)["webSocketDebuggerUrl"])
        try:
            page_state = harness.cdp_value(
                cdp.call(
                    "Runtime.evaluate",
                    {
                        "expression": """({
                          name: document.querySelector('#name-input').value,
                          plan: document.querySelector('#plan-select').value,
                          complete: getComputedStyle(document.querySelector('#complete')).display !== 'none',
                          scrollY: window.scrollY,
                          title: document.title
                        })""",
                        "returnByValue": True,
                    },
                )
            )
        finally:
            cdp.close()

        agent_result = json.loads(result.stdout) if result.stdout.strip() else {}
        expected = (
            result.returncode == 0
            and agent_result.get("status") == "complete"
            and agent_result.get("actions") == ["type", "select", "scroll", "submit"]
            and page_state.get("name") == "Ada"
            and page_state.get("plan") == "Pro"
            and page_state.get("complete") is True
            and page_state.get("scrollY", 0) > 0
        )
        output = {
            "ok": expected,
            "runner": args.runner,
            "agent": agent_result,
            "page": page_state,
            "stderr": result.stderr.strip(),
        }
        print(json.dumps(output, indent=2))
        return 0 if expected else 1
    finally:
        for process in reversed(processes):
            if process.poll() is None:
                process.send_signal(signal.SIGINT)
        for process in reversed(processes):
            try:
                process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                process.kill()
        shutil.rmtree(runtime_dir, ignore_errors=True)


if __name__ == "__main__":
    raise SystemExit(main())
