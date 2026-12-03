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
        argv = [
            self.policy.command,
            "propose",
            proposal.instruction or "",
            "--backend",
            self.policy.backend,
            *self._target_args(proposal.target_url, proposal.target_title),
        ]
        return self._run(argv)

    def execute(self, proposal: Proposal) -> CommandResult:
        argv = [
            self.policy.command,
            "click",
            proposal.instruction or "",
            "--backend",
            self.policy.backend,
            *self._target_args(proposal.target_url, proposal.target_title),
        ]
        if self.policy.backend == "cursor":
            argv.append("--lease")
        argv.append("--approve")
        return self._run(argv)

    def _run(self, argv: list[str]) -> CommandResult:
        completed = subprocess.run(
            argv,
            shell=False,
            check=False,
            capture_output=True,
            text=True,
            timeout=120,
        )
        return CommandResult(completed.returncode, completed.stdout, completed.stderr)
