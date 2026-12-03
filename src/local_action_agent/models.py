from __future__ import annotations

from dataclasses import dataclass
from typing import Any
from urllib.parse import urlparse

ALLOWED_STATUSES = {"act", "complete", "blocked"}
ALLOWED_ACTIONS = {"click"}


@dataclass(frozen=True)
class Proposal:
    status: str
    action: str | None = None
    instruction: str | None = None
    target_url: str | None = None
    target_title: str | None = None
    reason: str = ""

    @classmethod
    def from_dict(cls, value: Any) -> Proposal:
        if not isinstance(value, dict):
            raise TypeError("planner response must be a JSON object")
        expected = {"status", "action", "instruction", "target_url", "target_title", "reason"}
        extras = set(value) - expected
        if extras:
            raise ValueError(f"unexpected planner fields: {', '.join(sorted(extras))}")

        status = value.get("status")
        if status not in ALLOWED_STATUSES:
            raise ValueError(f"unsupported status: {status!r}")

        proposal = cls(
            status=status,
            action=value.get("action"),
            instruction=value.get("instruction"),
            target_url=value.get("target_url"),
            target_title=value.get("target_title"),
            reason=value.get("reason", ""),
        )
        proposal.validate()
        return proposal

    def validate(self) -> None:
        if self.status != "act":
            if self.action is not None or self.instruction is not None:
                raise ValueError("non-action responses cannot contain an action or instruction")
            return
        if self.action not in ALLOWED_ACTIONS:
            raise ValueError(f"unsupported action: {self.action!r}")
        if not isinstance(self.instruction, str) or not self.instruction.strip():
            raise ValueError("action instruction must be a non-empty string")
        if len(self.instruction) > 500:
            raise ValueError("action instruction is too long")
        if not self.target_url and not self.target_title:
            raise ValueError("an action requires target_url or target_title")
        if self.target_url:
            parsed = urlparse(self.target_url)
            if parsed.scheme not in {"http", "https", "file"} or not parsed.hostname:
                raise ValueError("target_url must be an absolute http, https, or file URL")

    @property
    def signature(self) -> tuple[str | None, str | None, str | None, str | None]:
        return (self.action, self.instruction, self.target_url, self.target_title)
