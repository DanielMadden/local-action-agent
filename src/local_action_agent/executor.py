from __future__ import annotations

import json
import subprocess
import time
from dataclasses import dataclass

from .models import Proposal
from .policy import ScreenAgentPolicy


@dataclass(frozen=True)
class CommandResult:
    returncode: int
    stdout: str
    stderr: str


class ScreenAgentExecutor:
    def __init__(self, policy: ScreenAgentPolicy):
        self.policy = policy
        self._last_dom_command_id: str | None = None

    def _target_args(self, target_url: str | None, target_title: str | None) -> list[str]:
        if target_url:
            return ["--target-url", target_url]
        if target_title:
            return ["--target-title", target_title]
        raise ValueError("target URL or title is required")

    def observe(self, target_url: str | None, target_title: str | None) -> CommandResult:
        argv = [
            self.policy.command,
            "inspect",
            "--backend",
            self.policy.backend,
            *self._target_args(target_url, target_title),
            "--dry-run",
        ]
        result = self._run(argv)
        self._last_dom_command_id = self._dom_command_id(result.stdout)
        context = ""
        if target_url:
            context += f"TARGET_URL: {target_url}\n"
        if target_title:
            context += f"TARGET_TITLE: {target_title}\n"
        return CommandResult(result.returncode, context + result.stdout, result.stderr)

    def propose(self, proposal: Proposal) -> CommandResult:
        if proposal.action in {"navigate", "scroll", "submit"}:
            return CommandResult(0, "typed action is structurally valid", "")
        argv = [
            self.policy.command,
            "propose",
            proposal.instruction or "",
            "--backend",
            self.policy.backend,
            *self._target_args(proposal.target_url, proposal.target_title),
        ]
        return self._run(argv)

    def execute(self, proposal: Proposal, approve_consequential: bool = False) -> CommandResult:
        argv = [
            self.policy.command,
            "act",
            proposal.action or "",
            proposal.instruction or "",
            *self._target_args(proposal.target_url, proposal.target_title),
            "--approve",
        ]
        stdin_value = None
        if proposal.value is not None:
            argv.append("--value-stdin")
            stdin_value = proposal.value
        if proposal.key is not None:
            argv.extend(["--key", proposal.key])
        if proposal.direction is not None:
            argv.extend(["--direction", proposal.direction])
        if proposal.pixels is not None:
            argv.extend(["--pixels", str(proposal.pixels)])
        if proposal.destination_url is not None:
            argv.extend(["--destination-url", proposal.destination_url])
        if approve_consequential:
            argv.append("--approve-consequential")
        result = self._run(argv, stdin_value=stdin_value)
        command_id = self._action_command_id(result.stdout)
        if result.returncode == 0 and command_id and proposal.action != "navigate":
            # Correlate the next observation with this exact command. Merely
            # waiting for any DOM change is insufficient because a delayed
            # report from the preceding action can otherwise look current.
            deadline = time.monotonic() + 2.5
            while time.monotonic() < deadline:
                time.sleep(0.05)
                observed = self.observe(proposal.target_url, proposal.target_title)
                if observed.returncode != 0:
                    break
                if self._last_dom_command_id == command_id:
                    break
        return result

    @staticmethod
    def _dom_command_id(stdout: str) -> str | None:
        try:
            payload = json.loads(stdout)
        except (json.JSONDecodeError, TypeError):
            return None
        notes = payload.get("summary", {}).get("notes", [])
        prefix = "dom_report_command_id="
        for note in notes if isinstance(notes, list) else []:
            if isinstance(note, str) and note.startswith(prefix):
                return note.removeprefix(prefix)
        return None

    @staticmethod
    def _action_command_id(stdout: str) -> str | None:
        try:
            payload = json.loads(stdout)
        except (json.JSONDecodeError, TypeError):
            return None
        command_id = payload.get("command_id")
        return command_id if isinstance(command_id, str) and command_id else None

    def _run(self, argv: list[str], stdin_value: str | None = None) -> CommandResult:
        completed = subprocess.run(
            argv,
            shell=False,
            check=False,
            capture_output=True,
            text=True,
            timeout=120,
            input=stdin_value,
        )
        return CommandResult(completed.returncode, completed.stdout, completed.stderr)
