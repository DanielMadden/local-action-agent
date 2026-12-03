from unittest.mock import patch

from local_action_agent.executor import ScreenAgentExecutor
from local_action_agent.models import Proposal
from local_action_agent.policy import ScreenAgentPolicy


def executor(backend="dom"):
    return ScreenAgentExecutor(ScreenAgentPolicy("screen-agent", backend, backend == "cursor"))


@patch("local_action_agent.executor.subprocess.run")
def test_instruction_is_one_literal_argument(run):
    run.return_value.returncode = 0
    run.return_value.stdout = "{}"
    run.return_value.stderr = ""
    hostile = 'click button; $(touch /tmp/should-not-exist)'
    value = Proposal("act", "click", hostile, "https://example.com", None, "test")
    executor().execute(value)
    argv = run.call_args.args[0]
    assert hostile in argv
    assert run.call_args.kwargs["shell"] is False
    assert "--approve" in argv


@patch("local_action_agent.executor.subprocess.run")
def test_cursor_requires_lease(run):
    run.return_value.returncode = 0
    run.return_value.stdout = "{}"
    run.return_value.stderr = ""
    value = Proposal("act", "click", "click Continue", "https://example.com", None, "test")
    executor("cursor").execute(value)
    assert run.call_args.args[0][1:3] == ["act", "click"]


@patch("local_action_agent.executor.subprocess.run")
def test_submit_passes_separate_approval(run):
    run.return_value.returncode = 0
    run.return_value.stdout = "{}"
    run.return_value.stderr = ""
    value = Proposal("act", "submit", "submit form", "https://example.com", None, "done")
    executor().execute(value, approve_consequential=True)
    assert "--approve-consequential" in run.call_args.args[0]


@patch("local_action_agent.executor.subprocess.run")
def test_typed_value_uses_stdin_not_process_arguments(run):
    run.return_value.returncode = 0
    run.return_value.stdout = "{}"
    run.return_value.stderr = ""
    value = Proposal(
        "act", "type", "type name", "https://example.com", None, "advance", value="Ada"
    )
    executor().execute(value)
    assert "Ada" not in run.call_args.args[0]
    assert "--value-stdin" in run.call_args.args[0]
    assert run.call_args.kwargs["input"] == "Ada"
