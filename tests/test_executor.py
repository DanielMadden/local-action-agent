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
    assert "--lease" in run.call_args.args[0]
