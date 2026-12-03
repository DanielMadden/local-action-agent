from __future__ import annotations

from dataclasses import dataclass, replace
from typing import Protocol

from .models import Proposal
from .policy import Policy


class Planner(Protocol):
    def plan(self, task: str, observation: str) -> Proposal: ...


class Executor(Protocol):
    def observe(self, target_url: str | None, target_title: str | None): ...
    def propose(self, proposal: Proposal): ...
    def execute(self, proposal: Proposal, approve_consequential: bool = False): ...


@dataclass(frozen=True)
class RunResult:
    status: str
    steps: int
    reason: str
    actions: tuple[str, ...] = ()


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
        approve_consequential: bool = False,
    ) -> RunResult:
        repeats: dict[tuple, int] = {}
        history: list[str] = []
        action_history: list[str] = []

        def finish(status: str, steps: int, reason: str) -> RunResult:
            return RunResult(status, steps, reason, tuple(action_history))

        current_url = target_url
        current_title = target_title
        observation_result = self.executor.observe(target_url, target_title)
        if observation_result.returncode != 0:
            return finish("error", 0, "initial observation failed")
        observation = observation_result.stdout

        for step in range(1, self.policy.runtime.max_steps + 1):
            planner_task = task
            if history:
                planner_task += "\n\nRUNTIME EXECUTION RECORD:\n" + "\n".join(history)
            proposal = self.planner.plan(planner_task, observation)
            if proposal.status == "act":
                proposal = replace(
                    proposal,
                    target_url=current_url,
                    target_title=current_title,
                )
                proposal.validate()
            if proposal.status == "complete":
                return finish("complete", step - 1, proposal.reason or "task complete")
            if proposal.status == "blocked":
                return finish("blocked", step - 1, proposal.reason or "planner blocked")

            allowed, reason = self.policy.authority.decide(proposal)
            if not allowed:
                return finish("denied", step - 1, reason)
            if self.policy.authority.requires_confirmation(proposal) and not approve_consequential:
                return finish(
                    "confirmation-required",
                    step - 1,
                    f"{proposal.action} requires explicit consequential approval",
                )

            repeats[proposal.signature] = repeats.get(proposal.signature, 0) + 1
            if repeats[proposal.signature] > self.policy.runtime.max_repeated_actions:
                return finish("stagnated", step - 1, "repeated action limit reached")

            proposed = self.executor.propose(proposal)
            if proposed.returncode != 0:
                return finish("blocked", step - 1, "Screen Agent could not resolve the action")
            if not execute:
                return finish("dry-run", 0, reason)

            action_result = self.executor.execute(
                proposal,
                approve_consequential=approve_consequential,
            )
            if action_result.returncode != 0:
                return finish("error", step - 1, "Screen Agent did not execute the action")
            action_history.append(proposal.action or "unknown")
            # Keep the trusted execution record structural. Instructions can
            # contain page-derived text and must not be promoted to trusted
            # prompt content; typed values are intentionally excluded too.
            history.append(f"Step {step}: {proposal.action} executed successfully.")

            next_url = (
                proposal.destination_url if proposal.action == "navigate" else proposal.target_url
            )
            if proposal.action == "navigate":
                current_url = proposal.destination_url
                current_title = None
            observation_result = self.executor.observe(next_url, current_title)
            if observation_result.returncode != 0:
                return finish("error", step, "post-action observation failed")
            observation = observation_result.stdout

        return finish("step-limit", self.policy.runtime.max_steps, "maximum steps reached")
