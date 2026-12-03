import pytest

from local_action_agent.models import Proposal


def test_valid_action():
    proposal = Proposal.from_dict(
        {
            "status": "act",
            "action": "click",
            "instruction": "click Continue",
            "target_url": "https://example.com/flow",
            "target_title": None,
            "reason": "advance",
        }
    )
    assert proposal.action == "click"


@pytest.mark.parametrize(
    "change",
    [
        {"status": "unknown"},
        {"action": "shell"},
        {"instruction": ""},
        {"target_url": "javascript:alert(1)"},
    ],
)
def test_rejects_invalid_action(change):
    value = {
        "status": "act",
        "action": "click",
        "instruction": "click Continue",
        "target_url": "https://example.com",
        "target_title": None,
        "reason": "advance",
    }
    value.update(change)
    with pytest.raises(ValueError):
        Proposal.from_dict(value)


def test_rejects_extra_fields():
    with pytest.raises(ValueError, match="unexpected"):
        Proposal.from_dict({"status": "complete", "reason": "done", "command": "rm -rf"})
