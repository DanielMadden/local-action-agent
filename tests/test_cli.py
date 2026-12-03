from io import StringIO

import pytest

from local_action_agent.cli import MAX_TASK_LENGTH, parser, task_from_args


def run_args(*values):
    return parser().parse_args(["run", *values, "--target-url", "https://example.com"])


def test_task_can_be_read_from_stdin_without_process_argument(monkeypatch):
    args = run_args("--task-stdin")
    monkeypatch.setattr("sys.stdin", StringIO("Inspect the fixture\n"))

    assert task_from_args(args) == "Inspect the fixture"
    assert args.task is None


def test_task_argument_and_stdin_are_mutually_exclusive():
    with pytest.raises(ValueError, match="either"):
        task_from_args(run_args("Inspect the fixture", "--task-stdin"))


@pytest.mark.parametrize("value", ["", "   ", "x" * (MAX_TASK_LENGTH + 1)])
def test_task_input_is_bounded(monkeypatch, value):
    args = run_args("--task-stdin")
    monkeypatch.setattr("sys.stdin", StringIO(value))

    with pytest.raises(ValueError):
        task_from_args(args)
