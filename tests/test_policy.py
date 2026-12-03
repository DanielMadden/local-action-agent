from local_action_agent.models import Proposal
from local_action_agent.policy import AuthorityPolicy


def authority(**overrides):
    values = {
        "allowed_actions": frozenset({"click"}),
        "denied_actions": frozenset(),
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
