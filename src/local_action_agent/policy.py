from __future__ import annotations

import tomllib
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import urlparse

from .models import Proposal


@dataclass(frozen=True)
class RuntimePolicy:
    max_steps: int
    max_repeated_actions: int
    default_mode: str


@dataclass(frozen=True)
class ModelPolicy:
    planner: str
    ollama_url: str
    timeout_seconds: int


@dataclass(frozen=True)
class ScreenAgentPolicy:
    command: str
    backend: str
    allow_cursor_fallback: bool


@dataclass(frozen=True)
class AuthorityPolicy:
    allowed_actions: frozenset[str]
    denied_actions: frozenset[str]
    confirmation_required_actions: frozenset[str]
    allowed_domains: tuple[str, ...]
    denied_domains: tuple[str, ...]
    allow_subdomains: bool

    def decide(self, proposal: Proposal) -> tuple[bool, str]:
        if proposal.status != "act":
            return False, "proposal is not an action"
        if proposal.action in self.denied_actions:
            return False, f"action {proposal.action!r} is explicitly denied"
        if proposal.action not in self.allowed_actions:
            return False, f"action {proposal.action!r} is not allowed"
        if not proposal.target_url:
            return False, "target_url is required for policy evaluation"

        host = (urlparse(proposal.target_url).hostname or "").lower().rstrip(".")
        if not host:
            return False, "target URL has no hostname"
        if any(self._matches(host, denied) for denied in self.denied_domains):
            return False, f"domain {host!r} is explicitly denied"
        if not any(self._matches(host, allowed) for allowed in self.allowed_domains):
            return False, f"domain {host!r} is not allowed"
        if proposal.action == "navigate":
            destination_host = (
                urlparse(proposal.destination_url or "").hostname or ""
            ).lower().rstrip(".")
            if any(self._matches(destination_host, denied) for denied in self.denied_domains):
                return False, f"destination domain {destination_host!r} is explicitly denied"
            if not any(
                self._matches(destination_host, allowed) for allowed in self.allowed_domains
            ):
                return False, f"destination domain {destination_host!r} is not allowed"
        return True, "allowed by owner policy"

    def requires_confirmation(self, proposal: Proposal) -> bool:
        return proposal.action in self.confirmation_required_actions or (
            proposal.action == "press" and proposal.key == "Enter"
        )

    def _matches(self, host: str, rule: str) -> bool:
        normalized = rule.lower().rstrip(".")
        if host == normalized:
            return True
        return self.allow_subdomains and host.endswith("." + normalized)


@dataclass(frozen=True)
class Policy:
    runtime: RuntimePolicy
    models: ModelPolicy
    screen_agent: ScreenAgentPolicy
    authority: AuthorityPolicy

    @classmethod
    def load(cls, path: str | Path) -> Policy:
        with Path(path).open("rb") as handle:
            raw = tomllib.load(handle)
        if raw.get("version") != 1:
            raise ValueError("unsupported or missing policy version")

        runtime = raw.get("runtime", {})
        models = raw.get("models", {})
        screen = raw.get("screen_agent", {})
        authority = raw.get("authority", {})

        result = cls(
            runtime=RuntimePolicy(
                max_steps=int(runtime.get("max_steps", 8)),
                max_repeated_actions=int(runtime.get("max_repeated_actions", 2)),
                default_mode=str(runtime.get("default_mode", "dry-run")),
            ),
            models=ModelPolicy(
                planner=str(models.get("planner", "qwen3-coder:30b")),
                ollama_url=str(models.get("ollama_url", "http://127.0.0.1:11434")),
                timeout_seconds=int(models.get("timeout_seconds", 180)),
            ),
            screen_agent=ScreenAgentPolicy(
                command=str(screen.get("command", "screen-agent")),
                backend=str(screen.get("backend", "dom")),
                allow_cursor_fallback=bool(screen.get("allow_cursor_fallback", False)),
            ),
            authority=AuthorityPolicy(
                allowed_actions=frozenset(authority.get("allowed_actions", [])),
                denied_actions=frozenset(authority.get("denied_actions", [])),
                confirmation_required_actions=frozenset(
                    authority.get("confirmation_required_actions", [])
                ),
                allowed_domains=tuple(authority.get("allowed_domains", [])),
                denied_domains=tuple(authority.get("denied_domains", [])),
                allow_subdomains=bool(authority.get("allow_subdomains", False)),
            ),
        )
        result.validate()
        return result

    def validate(self) -> None:
        if not 1 <= self.runtime.max_steps <= 100:
            raise ValueError("max_steps must be between 1 and 100")
        if not 1 <= self.runtime.max_repeated_actions <= 10:
            raise ValueError("max_repeated_actions must be between 1 and 10")
        if self.runtime.default_mode not in {"dry-run", "execute"}:
            raise ValueError("default_mode must be dry-run or execute")
        if self.screen_agent.backend not in {"dom", "accessibility", "window-vision", "cursor"}:
            raise ValueError("unsupported Screen Agent backend")
        if self.screen_agent.backend != "dom" and (
            self.authority.allowed_actions - {"click"}
        ):
            raise ValueError("typed browser actions currently require screen_agent.backend='dom'")
        if self.screen_agent.backend == "cursor" and not self.screen_agent.allow_cursor_fallback:
            raise ValueError("cursor backend requires allow_cursor_fallback=true")
        overlap = self.authority.allowed_actions & self.authority.denied_actions
        if overlap:
            raise ValueError(f"actions cannot be both allowed and denied: {sorted(overlap)}")
        if not self.authority.confirmation_required_actions <= self.authority.allowed_actions:
            raise ValueError("confirmation-required actions must also be allowed")
