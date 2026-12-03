
from local_action_agent.executor import CommandResult
from local_action_agent.loop import AgentLoop
from local_action_agent.models import Proposal
from local_action_agent.policy import (
    AuthorityPolicy,
    ModelPolicy,
    Policy,
    RuntimePolicy,
    ScreenAgentPolicy,
)


def policy(max_steps=3, repeats=1):
    return Policy(
        RuntimePolicy(max_steps, repeats, "dry-run"),
        ModelPolicy("model", "http://localhost:11434", 10),
        ScreenAgentPolicy("screen-agent", "dom", False),
        AuthorityPolicy(
            frozenset({"click", "submit"}),
            frozenset(),
            frozenset({"submit"}),
            ("example.com",),
            (),
            False,
        ),
    )


class FakePlanner:
    def __init__(self, proposals):
        self.proposals = iter(proposals)

    def plan(self, task, observation):
        return next(self.proposals)


class FakeExecutor:
    def __init__(self):
        self.executions = 0
        self.last_proposal = None

    def observe(self, target_url, target_title):
        return CommandResult(0, "page state", "")

    def propose(self, proposal):
        return CommandResult(0, "proposal", "")

    def execute(self, proposal, approve_consequential=False):
        self.executions += 1
        self.last_proposal = proposal
        return CommandResult(0, "executed", "")


ACTION = Proposal("act", "click", "click Continue", "https://example.com", None, "advance")


def test_dry_run_never_executes():
    executor = FakeExecutor()
    result = AgentLoop(policy(), FakePlanner([ACTION]), executor).run(
        "advance", "https://example.com", None, execute=False
    )
    assert result.status == "dry-run"
    assert executor.executions == 0


def test_executes_then_completes():
    executor = FakeExecutor()
    result = AgentLoop(
        policy(), FakePlanner([ACTION, Proposal("complete", reason="done")]), executor
    ).run("advance", "https://example.com", None, execute=True)
    assert result.status == "complete"
    assert executor.executions == 1
    assert result.actions == ("click",)


def test_repeated_action_stops():
    executor = FakeExecutor()
    result = AgentLoop(policy(repeats=1), FakePlanner([ACTION, ACTION]), executor).run(
        "advance", "https://example.com", None, execute=True
    )
    assert result.status == "stagnated"
    assert executor.executions == 1


def test_policy_denial_prevents_execution():
    executor = FakeExecutor()
    denied = Proposal("act", "click", "click Continue", "https://other.test", None, "advance")
    result = AgentLoop(policy(), FakePlanner([denied]), executor).run(
        "advance", "https://other.test", None, execute=True
    )
    assert result.status == "denied"
    assert executor.executions == 0


def test_loop_binds_model_action_to_trusted_run_target():
    executor = FakeExecutor()
    untrusted_target = Proposal(
        "act", "click", "click Continue", "https://other.test", None, "advance"
    )
    result = AgentLoop(
        policy(), FakePlanner([untrusted_target, Proposal("complete", reason="done")]), executor
    ).run("advance", "https://example.com", None, execute=True)

    assert result.status == "complete"
    assert executor.last_proposal.target_url == "https://example.com"


def test_submit_requires_explicit_consequential_approval():
    executor = FakeExecutor()
    submit = Proposal("act", "submit", "submit form", "https://example.com", None, "done")
    result = AgentLoop(policy(), FakePlanner([submit]), executor).run(
        "submit", "https://example.com", None, execute=True
    )
    assert result.status == "confirmation-required"
    assert executor.executions == 0
