from __future__ import annotations

from dataclasses import dataclass
from typing import Any
from urllib.parse import urlparse

ALLOWED_STATUSES = {"act", "complete", "blocked"}
ALLOWED_ACTIONS = {"click", "type", "select", "scroll", "press", "navigate", "submit"}
ALLOWED_KEYS = {
    "Enter",
    "Tab",
    "Escape",
    "ArrowUp",
    "ArrowDown",
    "ArrowLeft",
    "ArrowRight",
    "PageUp",
    "PageDown",
    "Home",
    "End",
    " ",
}


@dataclass(frozen=True)
class Proposal:
    status: str
    action: str | None = None
    instruction: str | None = None
    target_url: str | None = None
    target_title: str | None = None
    reason: str = ""
    value: str | None = None
    key: str | None = None
    direction: str | None = None
    pixels: int | None = None
    destination_url: str | None = None

    @classmethod
    def from_dict(cls, value: Any) -> Proposal:
        if not isinstance(value, dict):
            raise TypeError("planner response must be a JSON object")
        expected = {
            "status",
            "action",
            "instruction",
            "target_url",
            "target_title",
            "reason",
            "value",
            "key",
            "direction",
            "pixels",
            "destination_url",
        }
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
            value=value.get("value"),
            key=value.get("key"),
            direction=value.get("direction"),
            pixels=value.get("pixels"),
            destination_url=value.get("destination_url"),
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
        if self.action in {"type", "select"}:
            if not isinstance(self.value, str) or not self.value:
                raise ValueError(f"{self.action} requires a non-empty value")
            if len(self.value) > 10_000:
                raise ValueError("value exceeds 10,000 characters")
        elif self.value is not None:
            raise ValueError(f"{self.action} does not accept value")
        if self.action == "press":
            if self.key not in ALLOWED_KEYS:
                raise ValueError("press key is not allowlisted")
        elif self.key is not None:
            raise ValueError(f"{self.action} does not accept key")
        if self.action == "scroll":
            if self.direction not in {"up", "down"}:
                raise ValueError("scroll direction must be up or down")
            if not isinstance(self.pixels, int) or not 1 <= self.pixels <= 4000:
                raise ValueError("scroll pixels must be between 1 and 4000")
        elif self.direction is not None or self.pixels is not None:
            raise ValueError(f"{self.action} does not accept scroll parameters")
        if self.action == "navigate":
            parsed = urlparse(self.destination_url or "")
            if parsed.scheme not in {"http", "https"} or not parsed.hostname or parsed.username:
                raise ValueError("navigate requires a safe absolute HTTP(S) destination_url")
        elif self.destination_url is not None:
            raise ValueError(f"{self.action} does not accept destination_url")

    @property
    def signature(self) -> tuple[object, ...]:
        # Values may contain private data and never belong in repetition tracking.
        return (
            self.action,
            self.instruction,
            self.target_url,
            self.target_title,
            self.key,
            self.direction,
            self.pixels,
            self.destination_url,
            self.value is not None,
        )
