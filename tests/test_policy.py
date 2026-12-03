from local_action_agent.models import Proposal
from local_action_agent.policy import AuthorityPolicy


def authority(**overrides):
    values = {
        "allowed_actions": frozenset({"click"}),
        "denied_actions": frozenset(),
        "confirmation_required_actions": frozenset({"submit"}),
        "allowed_domains": ("example.com",),
        "denied_domains": (),
        "allow_subdomains": False,
    }
    values.update(overrides)
    return AuthorityPolicy(**values)


def proposal(url="https://example.com/path"):
    return Proposal("act", "click", "click Continue", url, None, "advance")


def test_exact_domain_allowed():
    assert authority().decide(proposal())[0] is True


def test_lookalike_domain_denied():
    allowed, _ = authority().decide(proposal("https://example.com.evil.test"))
    assert allowed is False


def test_subdomain_is_explicit():
    assert authority().decide(proposal("https://app.example.com"))[0] is False
    assert authority(allow_subdomains=True).decide(proposal("https://app.example.com"))[0] is True


def test_deny_wins():
    policy = authority(denied_domains=("example.com",))
    assert policy.decide(proposal())[0] is False


def test_title_only_action_fails_closed():
    value = Proposal("act", "click", "click Continue", None, "Page", "advance")
    assert authority().decide(value)[0] is False


def test_submit_requires_confirmation():
    value = Proposal("act", "submit", "submit form", "https://example.com", None, "done")
    assert authority().requires_confirmation(value) is True


def test_navigation_destination_must_be_allowed():
    value = Proposal(
        "act",
        "navigate",
        "open destination",
        "https://example.com",
        None,
        "advance",
        destination_url="https://other.test/path",
    )
    allowed, reason = authority(allowed_actions=frozenset({"click", "navigate"})).decide(value)
    assert allowed is False
    assert "destination" in reason


def test_press_enter_is_submission_capable():
    value = Proposal(
        "act", "press", "press Enter", "https://example.com", None, "advance", key="Enter"
    )
    assert authority().requires_confirmation(value) is True
