from __future__ import annotations

import subprocess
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
        return self._run(argv)

    def propose(self, proposal: Proposal) -> CommandResult:
        if proposal.action in {"navigate", "scroll"}:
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
        return self._run(argv, stdin_value=stdin_value)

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
