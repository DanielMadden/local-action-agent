from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol

from .models import Proposal
from .policy import Policy


class Planner(Protocol):
    def plan(self, task: str, observation: str) -> Proposal: ...


class Executor(Protocol):
    def observe(self, target_url: str | None, target_title: str | None): ...
    def propose(self, proposal: Proposal): ...
    def execute(self, proposal: Proposal): ...


@dataclass(frozen=True)
class RunResult:
    status: str
    steps: int
    reason: str


class AgentLoop:
    def __init__(self, policy: Policy, planner: Planner, executor: Executor):
        self.policy = policy
        self.planner = planner
        self.executor = executor

    def run(
        self,
        task: str,
        target_url: str | None,
        target_title: str | None,
        execute: bool = False,
    ) -> RunResult:
        repeats: dict[tuple, int] = {}
        observation_result = self.executor.observe(target_url, target_title)
        if observation_result.returncode != 0:
            return RunResult("error", 0, "initial observation failed")
        observation = observation_result.stdout

        for step in range(1, self.policy.runtime.max_steps + 1):
            proposal = self.planner.plan(task, observation)
            if proposal.status == "complete":
                return RunResult("complete", step - 1, proposal.reason or "task complete")
            if proposal.status == "blocked":
                return RunResult("blocked", step - 1, proposal.reason or "planner blocked")

            allowed, reason = self.policy.authority.decide(proposal)
            if not allowed:
                return RunResult("denied", step - 1, reason)

            repeats[proposal.signature] = repeats.get(proposal.signature, 0) + 1
            if repeats[proposal.signature] > self.policy.runtime.max_repeated_actions:
                return RunResult("stagnated", step - 1, "repeated action limit reached")

            proposed = self.executor.propose(proposal)
            if proposed.returncode != 0:
                return RunResult("blocked", step - 1, "Screen Agent could not resolve the action")
            if not execute:
                return RunResult("dry-run", 0, reason)

            action_result = self.executor.execute(proposal)
            if action_result.returncode != 0:
                return RunResult("error", step - 1, "Screen Agent did not execute the action")

            observation_result = self.executor.observe(proposal.target_url, proposal.target_title)
            if observation_result.returncode != 0:
                return RunResult("error", step, "post-action observation failed")
            observation = observation_result.stdout

        return RunResult("step-limit", self.policy.runtime.max_steps, "maximum steps reached")
