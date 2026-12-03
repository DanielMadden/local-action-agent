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


def test_valid_typed_actions():
    base = {
        "status": "act",
        "instruction": "perform action",
        "target_url": "https://example.com",
        "target_title": None,
        "reason": "advance",
        "value": None,
        "key": None,
        "direction": None,
        "pixels": None,
        "destination_url": None,
    }
    cases = [
        {"action": "type", "value": "Ada"},
        {"action": "select", "value": "Pro"},
        {"action": "scroll", "direction": "down", "pixels": 600},
        {"action": "press", "key": "Enter"},
        {"action": "navigate", "destination_url": "https://example.com/next"},
        {"action": "submit"},
    ]
    for case in cases:
        assert Proposal.from_dict({**base, **case}).action == case["action"]


def test_signature_never_contains_typed_value():
    proposal = Proposal(
        "act",
        "type",
        "type name",
        "https://example.com",
        None,
        "advance",
        value="private value",
    )
    assert "private value" not in proposal.signature
